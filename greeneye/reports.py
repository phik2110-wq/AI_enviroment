"""Nghiệp vụ báo cáo: lưu/đọc, phân tích AI chạy nền, điểm thưởng, chống trùng, thông báo."""
import datetime
import json
import threading
import time
import uuid

import requests
import streamlit as st

from .ai_vision import analyze_image_with_cloudflare, cloudflare_configured
from .config import get_setting
from .db import (
    download_stored_image, sb_delete, sb_insert, sb_insert_safe, sb_select, sb_update,
    sb_update_safe, storage_delete,
)
from .images import hash_distance, prepare_image
from .security import log_action
from .utils import VN_TZ, haversine_m, parse_iso_datetime, report_code

AI_AUTO_RETRY_LIMIT = 3
PENDING_AI_GRACE_SECONDS = 120
PENDING_SWEEP_INTERVAL = 60
PENDING_SWEEP_BATCH = 3
NEARBY_RADIUS_M = 30

# Các cột thêm bởi file upgrade_schema.sql; thiếu cột thì app vẫn chạy bình thường.
OPTIONAL_REPORT_COLUMNS = ("code", "image_hash", "waste_category", "urgency", "ai_feedback", "claimed_at",
                           "user_id", "reporter_username", "photo_flags", "privacy_note", "waste_volume",
                           "equipment", "cleanup_image_hash", "cleanup_ai_json", "cleanup_check",
                           "cleanup_review_note")
PHOTO_FLAG_NOTE = "⚠️ Ảnh nghi vấn: "


# ---------------- Đọc / ghi báo cáo ----------------

def insert_report(reporter_name, image_path, description, location, latitude, longitude,
                  image_hash=None, user_id=None, reporter_username=None,
                  photo_flags=None, privacy_note=None):
    report_id = str(uuid.uuid4())
    row = {
        "id": report_id,
        "code": report_code(report_id),
        "reporter_name": reporter_name,
        "user_id": user_id,
        "reporter_username": (reporter_username or "").lower() or None,
        "image_path": image_path,
        "description": description,
        "location": location,
        "latitude": latitude,
        "longitude": longitude,
        "status": "Đang xử lý",
        "image_hash": image_hash,
        "photo_flags": json.dumps(photo_flags, ensure_ascii=False) if photo_flags else None,
        "privacy_note": privacy_note,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    sb_insert_safe("reports", row, optional_keys=("code", "image_hash", "user_id", "reporter_username",
                                                 "photo_flags", "privacy_note"),
                   return_rows=False)
    return report_id


def save_ai_result(report_id, parsed, raw_data):
    valid = parsed.get("contains_waste", False) and parsed.get("is_waste_amount_sufficient", False)
    if parsed.get("needs_review"):
        status = "Cần xem lại"
    else:
        status = "Đã duyệt" if valid else "Spam/Từ chối"

    sb_update_safe(
        "reports", {"id": report_id},
        {
            "status": status,
            "ai_result": parsed.get("natural_report", ""),
            "ai_raw_json": json.dumps(parsed, ensure_ascii=False, indent=2),
            "ai_analyzed": True,
            "ai_error": None,
            "waste_category": parsed.get("waste_category") or None,
            "urgency": parsed.get("urgency") or None,
            "waste_volume": parsed.get("volume_level") or None,
            "equipment": parsed.get("needed_equipment") or None,
        },
        optional_keys=("waste_category", "urgency", "waste_volume", "equipment"),
    )
    return status


def save_ai_error(report_id, error_text):
    sb_update("reports", {"id": report_id},
              {"status": "Lỗi AI", "ai_analyzed": False, "ai_error": str(error_text)})


def get_report(report_id):
    rows = sb_select("reports", {"select": "*", "id": f"eq.{report_id}", "limit": "1"})
    return rows[0] if rows else None


def get_reports(status=None):
    params = {"select": "*", "order": "created_at.desc"}
    if status:
        params["status"] = f"eq.{status}"
    return sb_select("reports", params)


@st.cache_data(ttl=30, show_spinner=False)
def cached_all_reports():
    """Bản có cache 30 giây cho các trang chỉ xem (bản đồ, xếp hạng)."""
    return get_reports()


@st.cache_data(ttl=30, show_spinner=False)
def cached_status_rows():
    return sb_select("reports", {"select": "status"})


def delete_report(report_id):
    row = get_report(report_id)
    if not row:
        return
    for path in (row.get("image_path"), row.get("cleanup_image_path")):
        if path:
            try:
                storage_delete(path)
            except Exception:
                pass
    sb_delete("reports", {"id": report_id})
    log_action("xóa báo cáo", report_id)


def mark_ai_feedback(report_id, ai_was_right):
    """Nhân viên xác nhận AI đúng/sai để đo độ chính xác."""
    try:
        sb_update("reports", {"id": report_id}, {"ai_feedback": "dung" if ai_was_right else "sai"})
    except Exception:
        pass
    log_action("phản hồi AI", report_id, "đúng" if ai_was_right else "sai")


# ---------------- Điểm thưởng ----------------

def _add_points(table_name, name, points):
    name = (name or "").strip()
    if not name:
        return
    existing = sb_select(table_name, {"select": "name,points", "name": f"eq.{name}", "limit": "1"})
    if existing:
        current = int(existing[0].get("points") or 0)
        sb_update(table_name, {"name": name}, {"points": current + int(points)})
    else:
        sb_insert(table_name, {"name": name, "points": int(points)}, return_rows=False)


def add_team_points(name, points):
    _add_points("team_points", name, points)


def add_user_points(name, points):
    _add_points("user_points", name, points)


# ---------------- Chống trùng ----------------

def find_duplicate_image(h):
    try:
        rows = sb_select("reports", {
            "select": "id,code,image_hash", "image_hash": "not.is.null",
            "order": "created_at.desc", "limit": "500",
        })
    except Exception:
        return None  # chưa chạy SQL nâng cấp: bỏ qua kiểm tra
    for r in rows:
        try:
            if hash_distance(h, r["image_hash"]) <= 4:
                return r
        except Exception:
            continue
    return None


def find_duplicate_cleanup_image(h):
    """Ảnh sau dọn đã từng được dùng cho nhiệm vụ khác (gian lận dùng lại ảnh)."""
    try:
        rows = sb_select("reports", {
            "select": "id,code,cleanup_image_hash", "cleanup_image_hash": "not.is.null",
            "order": "created_at.desc", "limit": "500",
        })
    except Exception:
        return None
    for r in rows:
        try:
            if hash_distance(h, r["cleanup_image_hash"]) <= 4:
                return r
        except Exception:
            continue
    return None


def find_nearby_open_report(lat, lng):
    params = {
        "select": "id,code,latitude,longitude",
        "status": "in.(Đang xử lý,Đã duyệt,Đang dọn,Cần xem lại)",
        "limit": "500",
    }
    try:
        rows = sb_select("reports", params)
    except Exception:
        params["select"] = "id,latitude,longitude"  # chưa chạy SQL nâng cấp (chưa có cột code)
        rows = sb_select("reports", params)
    for r in rows:
        try:
            if haversine_m(lat, lng, float(r["latitude"]), float(r["longitude"])) <= NEARBY_RADIUS_M:
                return r
        except (TypeError, ValueError):
            continue
    return None


# ---------------- Thông báo Telegram (tùy chọn) ----------------

def notify_telegram(text):
    token, chat = get_setting("TELEGRAM_BOT_TOKEN"), get_setting("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return

    def _send():
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": text}, timeout=10)
        except Exception:
            pass

    threading.Thread(target=_send, daemon=True).start()


# ---------------- Phân tích AI chạy nền ----------------

@st.cache_resource
def _ai_runtime():
    """Trạng thái dùng chung cho toàn bộ phiên và mọi lần chạy lại của app."""
    return {
        "lock": threading.Lock(),
        "in_progress": set(),
        "retries": {},
        "last_sweep": 0.0,
        "slots": threading.BoundedSemaphore(2),
    }


def apply_photo_flags(report_id, status, parsed, flags):
    """Ảnh bị cắm cờ nghi vấn thì không tự duyệt: chuyển sang 'Cần xem lại' cho nhân viên quyết định."""
    if not flags or status != "Đã duyệt":
        return status
    note = PHOTO_FLAG_NOTE + "; ".join(flags) + ". " + str(parsed.get("natural_report", ""))
    sb_update("reports", {"id": report_id}, {"status": "Cần xem lại", "ai_result": note.strip()})
    return "Cần xem lại"


def process_report_ai(report_id, prepared=None, flags=None):
    """Phân tích AI cho một báo cáo rồi lưu kết quả. KHÔNG dùng st.* nên chạy được trong luồng nền.
    Trả về trạng thái mới, hoặc None nếu báo cáo đang được xử lý ở nơi khác."""
    ai = _ai_runtime()
    with ai["lock"]:
        if report_id in ai["in_progress"]:
            return None
        ai["in_progress"].add(report_id)
    try:
        if not cloudflare_configured():
            save_ai_error(
                report_id,
                "Chưa cấu hình Cloudflare Workers AI. Hãy kiểm tra CLOUDFLARE_ACCOUNT_ID và "
                "CLOUDFLARE_AUTH_TOKEN/CLOUDFLARE_API_TOKEN.",
            )
            return "Lỗi AI"

        row = None
        if prepared is None:
            row = get_report(report_id)
            if not row:
                return None
            prepared = prepare_image(download_stored_image(row["image_path"]))

        with ai["slots"]:
            parsed, raw_ai = analyze_image_with_cloudflare(prepared)
        status = save_ai_result(report_id, parsed, raw_ai)
        if flags is None and row is not None and row.get("photo_flags"):
            try:
                flags = json.loads(row["photo_flags"])
            except Exception:
                flags = None
        status = apply_photo_flags(report_id, status, parsed, flags)

        if status == "Đã duyệt":
            notify_telegram(f"🆕 Báo cáo mới #{report_code(report_id)} đã duyệt, đang chờ đội dọn dẹp.")
        return status
    except Exception as exc:
        try:
            save_ai_error(report_id, str(exc))
        except Exception:
            pass
        return "Lỗi AI"
    finally:
        with ai["lock"]:
            ai["in_progress"].discard(report_id)


def start_ai_analysis_in_background(report_id, prepared, flags=None):
    threading.Thread(target=process_report_ai, args=(report_id, prepared, flags), daemon=True).start()


def _sweep_pending_reports():
    ai = _ai_runtime()
    try:
        cutoff = (
            datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(seconds=PENDING_AI_GRACE_SECONDS)
        ).isoformat()
        rows = sb_select("reports", {
            "select": "id", "status": "eq.Đang xử lý", "created_at": f"lt.{cutoff}",
            "order": "created_at.asc", "limit": str(PENDING_SWEEP_BATCH),
        })
        for row in rows:
            process_report_ai(row["id"])

        error_rows = sb_select("reports", {
            "select": "id", "status": "eq.Lỗi AI", "order": "created_at.asc", "limit": "2",
        })
        for row in error_rows:
            with ai["lock"]:
                tries = ai["retries"].get(row["id"], 0)
                if tries >= AI_AUTO_RETRY_LIMIT:
                    continue
                ai["retries"][row["id"]] = tries + 1
            process_report_ai(row["id"])
    except Exception:
        pass


def kick_pending_sweep():
    """Nhặt lại các báo cáo bị kẹt 'Đang xử lý' (ví dụ app khởi động lại giữa chừng)."""
    ai = _ai_runtime()
    now = time.time()
    with ai["lock"]:
        if now - ai["last_sweep"] < PENDING_SWEEP_INTERVAL:
            return
        ai["last_sweep"] = now
    threading.Thread(target=_sweep_pending_reports, daemon=True).start()


# ---------------- Ưu tiên nhiệm vụ cho đội dọn dẹp ----------------

_VOLUME_ORDER = {"rất nhiều": 0, "nhiều": 1, "vừa": 2, "ít": 3}
_SEV_ORDER = {"khẩn cấp": 0, "nghiêm trọng": 0, "cao": 1, "nặng": 1, "trung bình": 2, "thấp": 3, "nhẹ": 3}


def ai_json(row):
    try:
        return json.loads(row.get("ai_raw_json") or "{}")
    except Exception:
        return {}


def task_sort_key(row):
    """Khẩn cấp/nặng lên trước, cùng mức thì báo cáo cũ hơn lên trước."""
    level = str(row.get("urgency") or ai_json(row).get("urgency") or ai_json(row).get("severity") or "")
    volume = str(row.get("waste_volume") or ai_json(row).get("volume_level") or "").strip().lower()
    return (_SEV_ORDER.get(level.strip().lower(), 2), _VOLUME_ORDER.get(volume, 2), str(row.get("created_at") or ""))


def maps_link(row):
    if row.get("latitude") is None or row.get("longitude") is None:
        return ""
    return f"https://www.google.com/maps/dir/?api=1&destination={row['latitude']},{row['longitude']}"


def wait_label(row):
    """Thời gian báo cáo đã chờ (không nêu mốc hạn xử lý): đội dọn dẹp xử lý nhanh nhất có thể."""
    from .utils import parse_iso_datetime
    dt = parse_iso_datetime(row.get("claimed_at") or row.get("created_at"))
    if not dt:
        return ""
    minutes = int((datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() // 60)
    if minutes < 1:
        return "⏱️ Vừa gửi"
    if minutes < 60:
        return f"⏱️ Đã chờ {minutes} phút"
    hours, mins = divmod(minutes, 60)
    if hours < 24:
        return f"⏱️ Đã chờ {hours} giờ" + (f" {mins} phút" if mins else "")
    return f"⏱️ Đã chờ {hours // 24} ngày {hours % 24} giờ"


# ---------------- Điểm thưởng theo tài khoản ----------------

POINTS_PER_REPORT = 5
POINTS_PER_CLEANUP = 10
DAILY_SCORING_CAP = 10   # mỗi tài khoản chỉ được tính điểm tối đa 10 báo cáo hợp lệ / ngày
SCORING_STATUSES = {"Đã duyệt", "Đang dọn", "Chờ xác minh dọn", "Đã dọn"}


def user_scores(rows):
    """Tính điểm theo tài khoản từ danh sách báo cáo. Trả {username: {name, reports, points}}.
    Chỉ tính báo cáo gắn với tài khoản; mỗi ngày tối đa DAILY_SCORING_CAP báo cáo được tính điểm."""
    per_day, display = {}, {}
    for r in rows:
        uname = str(r.get("reporter_username") or "").strip().lower()
        if not uname or r.get("status") not in SCORING_STATUSES:
            continue
        dt = parse_iso_datetime(r.get("created_at"))
        day = dt.astimezone(VN_TZ).date() if dt else None
        per_day[(uname, day)] = per_day.get((uname, day), 0) + 1
        display[uname] = r.get("reporter_name") or uname
    scores = {}
    for (uname, _day), count in per_day.items():
        counted = min(count, DAILY_SCORING_CAP)
        entry = scores.setdefault(uname, {"name": display[uname], "reports": 0, "points": 0})
        entry["reports"] += counted
        entry["points"] += counted * POINTS_PER_REPORT
    return scores


@st.cache_data(ttl=20, show_spinner=False)
def cached_user_reports(username):
    """Báo cáo của một tài khoản (cache 20 giây)."""
    try:
        return sb_select("reports", {
            "select": "id,code,status,created_at,reporter_name,reporter_username,location,description",
            "reporter_username": f"eq.{str(username).lower()}",
            "order": "created_at.desc",
            "limit": "1000",
        })
    except Exception:
        return []


def user_points(username):
    return user_scores(cached_user_reports(username)).get(str(username).lower(), {}).get("points", 0)
