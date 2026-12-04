"""Hàm tiện ích thuần (không phụ thuộc Streamlit)."""
import datetime
import math
import re
import unicodedata

VN_TZ = datetime.timezone(datetime.timedelta(hours=7))


def fold(text):
    """Bỏ dấu tiếng Việt, hạ chữ thường, gom khoảng trắng để so khớp bền hơn."""
    text = unicodedata.normalize("NFD", str(text or "").lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = text.replace("đ", "d")
    return re.sub(r"\s+", " ", text).strip()


def parse_iso_datetime(value):
    """Đọc chuỗi thời gian ISO của Supabase (mặc định UTC) thành datetime có múi giờ."""
    text = str(value or "").strip()
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.\d+)?(Z|[+-]\d{2}:?\d{2})?", text)
    if not m:
        return None
    try:
        dt = datetime.datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    tz = m.group(3)
    if tz and tz != "Z":
        sign = 1 if tz[0] == "+" else -1
        digits = tz[1:].replace(":", "")
        offset = datetime.timedelta(hours=int(digits[:2]), minutes=int(digits[2:4]))
        return dt.replace(tzinfo=datetime.timezone(sign * offset))
    return dt.replace(tzinfo=datetime.timezone.utc)


def format_vn_time(value, with_ago=True):
    """Ví dụ: '21:35 ngày 05/11/2026 (2 giờ trước)' theo giờ Việt Nam."""
    dt = parse_iso_datetime(value)
    if not dt:
        return "Chưa rõ"
    text = dt.astimezone(VN_TZ).strftime("%H:%M ngày %d/%m/%Y")
    if with_ago:
        secs = int((datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds())
        if secs < 0:
            ago = ""
        elif secs < 60:
            ago = "vừa xong"
        elif secs < 3600:
            ago = f"{secs // 60} phút trước"
        elif secs < 86400:
            ago = f"{secs // 3600} giờ trước"
        else:
            ago = f"{secs // 86400} ngày trước"
        if ago:
            text += f" ({ago})"
    return text


def looks_like_gibberish(text, min_chars=6):
    """Phát hiện nội dung gõ bừa như 'Aaaaaaa' hoặc 'A'."""
    collapsed = re.sub(r"(.)\1{2,}", r"\1", fold(text))
    alnum = re.sub(r"[^a-z0-9]", "", collapsed)
    return len(alnum) < min_chars or len(set(alnum)) <= 2


def report_code(report_id):
    """Mã báo cáo ngắn; UUID thật vẫn giữ nguyên trong database."""
    raw = re.sub(r"[^A-Fa-f0-9]", "", str(report_id or "")).upper()
    return f"QL-{raw[:6]}" if raw else "QL-000000"


def report_title(row):
    return report_code(row.get("id"))


def parse_location_coordinates(location):
    if not location:
        return None, None
    patterns = [
        r"(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?)",
        r"lat(?:itude)?\s*[:=]\s*(-?\d+(?:\.\d+)?).*?lon(?:gitude)?\s*[:=]\s*(-?\d+(?:\.\d+)?)",
    ]
    for pattern in patterns:
        match = re.search(pattern, location, re.I | re.S)
        if match:
            try:
                return float(match.group(1)), float(match.group(2))
            except Exception:
                pass
    return None, None


def haversine_m(lat1, lng1, lat2, lng2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(a))


# (điểm cần đạt, biểu tượng, tên)
BADGES = [(0, "🌱", "Người mới"), (20, "🌿", "Người giữ sạch"),
          (50, "🥇", "Công dân tích cực"), (100, "💎", "Chiến binh xanh")]


def badge_for(points):
    name = BADGES[0]
    for need, icon, label in BADGES:
        if points >= need:
            name = (need, icon, label)
    return f"{name[1]} {name[2]}"


def badge_progress(points):
    """Trả (phần_trăm, điểm_còn_thiếu, tên_danh_hiệu_kế). Đã tối đa thì (100, 0, None)."""
    for need, _icon, label in BADGES:
        if points < need:
            return int(points / need * 100), need - points, label
    return 100, 0, None
