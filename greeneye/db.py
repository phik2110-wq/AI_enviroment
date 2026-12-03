"""Supabase: Postgres (REST) và Storage."""
import datetime
import json
import os
import threading
import time
from urllib.parse import quote

import requests
import streamlit as st

from . import config as cfg
from .config import SPAM_RETENTION_DAYS


@st.cache_resource
def _http():
    """Dùng chung một Session để tái sử dụng kết nối tới Supabase."""
    session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=20)
    session.mount("https://", adapter)
    return session


def supabase_configured():
    return bool(cfg.SUPABASE_URL and cfg.SUPABASE_KEY)


def supabase_server_key_configured():
    return bool(cfg.SUPABASE_URL and (cfg.SUPABASE_SERVICE_ROLE_KEY or cfg.SUPABASE_SECRET_KEY))


def _headers(extra=None):
    if not supabase_configured():
        raise RuntimeError(
            "Chưa cấu hình SUPABASE_URL và SUPABASE_SERVICE_ROLE_KEY (hoặc SUPABASE_SECRET_KEY)."
        )
    headers = {
        "apikey": cfg.SUPABASE_KEY,
        "Authorization": f"Bearer {cfg.SUPABASE_KEY}",
        "Content-Type": "application/json",
    }
    if extra:
        headers.update(extra)
    return headers


def _detail_text(response):
    try:
        detail = response.json()
    except Exception:
        detail = response.text
    return detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)


def _request(method, url, **kwargs):
    headers = _headers(kwargs.pop("headers", {}))
    try:
        response = _http().request(method, url, headers=headers, timeout=30, **kwargs)
    except requests.RequestException as exc:
        raise RuntimeError(f"Không kết nối được Supabase: {exc}") from exc
    if not response.ok:
        raise RuntimeError(f"Supabase HTTP {response.status_code}: {_detail_text(response)[:3000]}")
    if not response.content:
        return None
    try:
        return response.json()
    except Exception:
        return response.text


def _table_url(table):
    return f"{cfg.SUPABASE_URL}/rest/v1/{table}"


def sb_select(table, params=None):
    return _request("GET", _table_url(table), params=params or {"select": "*"}) or []


def sb_insert(table, payload, return_rows=True):
    prefer = "return=representation" if return_rows else "return=minimal"
    return _request("POST", _table_url(table), headers={"Prefer": prefer}, json=payload) or []


def sb_update(table, filters, payload):
    params = {key: f"eq.{value}" for key, value in filters.items()}
    params["select"] = "*"
    return _request(
        "PATCH", _table_url(table), params=params,
        headers={"Prefer": "return=representation"}, json=payload,
    ) or []


def sb_delete(table, filters):
    params = {key: f"eq.{value}" for key, value in filters.items()}
    return _request(
        "DELETE", _table_url(table), params=params,
        headers={"Prefer": "return=representation"},
    ) or []


def sb_update_safe(table, filters, payload, optional_keys=()):
    """Cập nhật; nếu cột mới chưa có trong DB (chưa chạy SQL nâng cấp) thì thử lại không có các cột đó."""
    try:
        return sb_update(table, filters, payload)
    except RuntimeError:
        if not optional_keys:
            raise
        trimmed = {k: v for k, v in payload.items() if k not in optional_keys}
        return sb_update(table, filters, trimmed)


def sb_insert_safe(table, payload, optional_keys=(), return_rows=True):
    try:
        return sb_insert(table, payload, return_rows=return_rows)
    except RuntimeError:
        if not optional_keys:
            raise
        trimmed = {k: v for k, v in payload.items() if k not in optional_keys}
        return sb_insert(table, trimmed, return_rows=return_rows)


# ---------------- Storage ----------------

def storage_upload(image_bytes: bytes, path: str):
    if not supabase_configured():
        raise RuntimeError("Chưa cấu hình Supabase Storage.")
    if not supabase_server_key_configured():
        raise RuntimeError(
            "Supabase đang dùng key công khai/anon nên Storage bị RLS chặn. "
            "Hãy thêm SUPABASE_SECRET_KEY (sb_secret_...) hoặc SUPABASE_SERVICE_ROLE_KEY vào Streamlit Secrets."
        )
    url = f"{cfg.SUPABASE_URL}/storage/v1/object/{cfg.SUPABASE_BUCKET}/{path.lstrip('/')}"
    headers = _headers({"Content-Type": "image/jpeg", "x-upsert": "false", "Cache-Control": "31536000"})
    try:
        response = _http().post(url, headers=headers, data=image_bytes, timeout=60)
    except requests.RequestException as exc:
        raise RuntimeError(f"Không tải ảnh lên Supabase Storage: {exc}") from exc
    if not response.ok:
        detail_text = _detail_text(response)
        if response.status_code in (401, 403) and "row-level security" in detail_text.lower():
            raise RuntimeError(
                "Supabase Storage từ chối upload (RLS). Hãy dùng SUPABASE_SECRET_KEY (sb_secret_...) "
                "hoặc SUPABASE_SERVICE_ROLE_KEY, hoặc chạy policy Storage trong file schema SQL. "
                f"Chi tiết: {detail_text[:1800]}"
            )
        raise RuntimeError(f"Storage upload HTTP {response.status_code}: {detail_text[:2500]}")
    return path.lstrip("/")


def storage_public_url(path: str):
    if not path:
        return ""
    if str(path).startswith(("http://", "https://")):
        return str(path)
    encoded = "/".join(quote(part, safe="") for part in str(path).strip("/").split("/"))
    return f"{cfg.SUPABASE_URL}/storage/v1/object/public/{cfg.SUPABASE_BUCKET}/{encoded}"


def storage_delete(path: str):
    if not path or str(path).startswith(("http://", "https://")):
        return
    clean = str(path).strip("/")
    if not clean:
        return
    url = f"{cfg.SUPABASE_URL}/storage/v1/object/{cfg.SUPABASE_BUCKET}/{clean}"
    try:
        response = _http().delete(url, headers=_headers(), timeout=30)
    except requests.RequestException as exc:
        raise RuntimeError(f"Không xóa được ảnh trên Supabase Storage: {exc}") from exc
    if not response.ok and response.status_code != 404:
        raise RuntimeError(f"Storage delete HTTP {response.status_code}: {_detail_text(response)[:2000]}")


def show_stored_image(path, caption=None):
    """Hiển thị ảnh từ Supabase URL; fallback local chỉ để tương thích dữ liệu cũ."""
    if not path:
        return False
    path = str(path)
    if path.startswith(("http://", "https://")):
        st.image(path, caption=caption, use_container_width=True)
        return True
    if os.path.exists(path):
        st.image(path, caption=caption, use_container_width=True)
        return True
    if supabase_configured():
        try:
            st.image(storage_public_url(path), caption=caption, use_container_width=True)
            return True
        except Exception:
            pass
    return False


def download_stored_image(path: str):
    if not path:
        raise FileNotFoundError("Không có đường dẫn ảnh.")
    path = str(path)
    if path.startswith(("http://", "https://")):
        response = requests.get(path, timeout=30)
        response.raise_for_status()
        return response.content
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    if not supabase_configured():
        raise FileNotFoundError("Ảnh không còn trên máy và Supabase chưa được cấu hình.")
    response = requests.get(storage_public_url(path), timeout=30)
    response.raise_for_status()
    return response.content


# ---------------- Khởi tạo / dọn dẹp ----------------

@st.cache_resource
def _cleanup_state():
    return {"last": 0.0, "lock": threading.Lock()}


def cleanup_expired_spam():
    """Xóa báo cáo Spam quá hạn. Chỉ chạy tối đa 1 lần / 10 phút (trước đây chạy mỗi lần tải trang)."""
    if not supabase_configured():
        return
    state = _cleanup_state()
    with state["lock"]:
        if time.time() - state["last"] < 600:
            return
        state["last"] = time.time()

    cutoff = (
        datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=SPAM_RETENTION_DAYS)
    ).isoformat()
    rows = sb_select("reports", {
        "select": "id,image_path,cleanup_image_path,created_at",
        "status": "eq.Spam/Từ chối",
        "created_at": f"lt.{cutoff}",
    })
    for row in rows:
        for path in (row.get("image_path"), row.get("cleanup_image_path")):
            if path:
                try:
                    storage_delete(path)
                except Exception:
                    pass
        sb_delete("reports", {"id": row.get("id")})


def init_db():
    """Schema tạo một lần bằng SQL trong Dashboard. Ở đây chỉ kiểm tra kết nối (1 lần mỗi phiên)."""
    if st.session_state.get("_db_ok"):
        return
    if not supabase_configured():
        found, err = cfg.secrets_overview()
        st.error(
            "🔴 Chưa cấu hình lưu trữ bền vững. Hãy thêm SUPABASE_URL và "
            "SUPABASE_SERVICE_ROLE_KEY (hoặc SUPABASE_SECRET_KEY) vào Streamlit Secrets."
        )
        st.info(
            "🔎 Chẩn đoán: app đang thấy các khóa Secrets: "
            + (", ".join(found) if found else "(không có khóa nào)")
            + (f". Lỗi đọc Secrets: {err}" if err else "")
            + ". Nếu danh sách trống hoặc thiếu SUPABASE_URL: kiểm tra ô Secrets đã bấm Save chưa, "
            "rồi vào Manage app > ⋮ > Reboot app."
        )
        st.stop()
    try:
        sb_select("reports", {"select": "id", "limit": "1"})
    except Exception as exc:
        st.error(
            "❌ Supabase chưa sẵn sàng. Hãy chạy SQL schema được cung cấp kèm app "
            f"trong Supabase SQL Editor. Chi tiết: {exc}"
        )
        st.stop()
    st.session_state["_db_ok"] = True
