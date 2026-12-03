"""Cấu hình chung. Mọi khóa bí mật (PIN, API key) đọc từ Streamlit Secrets hoặc biến môi trường.

Các giá trị bí mật được đọc LƯỜI (mỗi lần truy cập) nên đổi Secrets là có hiệu lực,
không bị kẹt giá trị cũ trong bộ nhớ.
"""
import os

import streamlit as st

CF_MODEL = "@cf/meta/llama-3.2-11b-vision-instruct"
MAX_IMAGE_MB = 10
SPAM_RETENTION_DAYS = 7

DEFAULT_LAT = 10.9570
DEFAULT_LNG = 106.8427

# Khu vực phục vụ (lat_min, lat_max, lng_min, lng_max)
SERVICE_BOUNDS = (10.80, 11.10, 106.70, 107.10)


def get_setting(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, default)


def secrets_overview():
    """Trả (danh_sách_tên_khóa_đã_thấy, lỗi). Chỉ trả TÊN, không trả giá trị."""
    try:
        return sorted(str(k) for k in st.secrets.keys()), ""
    except Exception as exc:
        return [], str(exc)


def _supabase_key():
    return (
        get_setting("SUPABASE_SERVICE_ROLE_KEY").strip()
        or get_setting("SUPABASE_SECRET_KEY").strip()
        or get_setting("SUPABASE_KEY").strip()
    )


_LAZY = {
    "SUPABASE_URL": lambda: get_setting("SUPABASE_URL").strip().rstrip("/"),
    "SUPABASE_SERVICE_ROLE_KEY": lambda: get_setting("SUPABASE_SERVICE_ROLE_KEY").strip(),
    "SUPABASE_SECRET_KEY": lambda: get_setting("SUPABASE_SECRET_KEY").strip(),
    "SUPABASE_PUBLIC_KEY": lambda: get_setting("SUPABASE_KEY").strip(),
    "SUPABASE_KEY": _supabase_key,
    "SUPABASE_BUCKET": lambda: get_setting("SUPABASE_BUCKET", "urban-greeneye").strip(),
    "CF_ACCOUNT_ID": lambda: get_setting("CLOUDFLARE_ACCOUNT_ID").strip(),
    "CF_AUTH_TOKEN": lambda: (
        get_setting("CLOUDFLARE_AUTH_TOKEN") or get_setting("CLOUDFLARE_API_TOKEN")
    ).strip(),
}


def __getattr__(name):
    getter = _LAZY.get(name)
    if getter is None:
        raise AttributeError(name)
    return getter()
