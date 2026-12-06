"""Kiểm tra ảnh cũ / ảnh không chụp tại chỗ bằng thông tin EXIF (giờ chụp, GPS, phần mềm chỉnh sửa).
Ảnh không có EXIF thì bỏ qua (nhiều ứng dụng xóa EXIF), chỉ cắm cờ khi có dấu hiệu rõ ràng."""
import datetime
from io import BytesIO

from PIL import Image

from .images import exif_gps
from .utils import VN_TZ, haversine_m, parse_iso_datetime

REPORT_PHOTO_MAX_AGE_HOURS = 48
REPORT_GPS_TOLERANCE_M = 500
CLEANUP_GPS_TOLERANCE_M = 300
CLEANUP_EARLY_TOLERANCE_MIN = 10
_EDIT_SOFTWARE = ("photoshop", "lightroom", "canva", "picsart", "snapseed", "gimp", "facetune", "adobe")


def _parse_exif_time(text, offset=None):
    """'2026:12:04 10:30:00' (+ '+07:00' nếu có) -> datetime có múi giờ. Mặc định giờ Việt Nam."""
    try:
        naive = datetime.datetime.strptime(str(text).strip("\x00 "), "%Y:%m:%d %H:%M:%S")
    except Exception:
        return None
    tz = VN_TZ
    if offset:
        try:
            o = str(offset).strip("\x00 ")
            sign = -1 if o[0] == "-" else 1
            hh, mm = o[1:].split(":")
            tz = datetime.timezone(sign * datetime.timedelta(hours=int(hh), minutes=int(mm)))
        except Exception:
            tz = VN_TZ
    return naive.replace(tzinfo=tz)


def read_exif_info(raw: bytes):
    """Đọc giờ chụp, GPS, phần mềm từ ảnh GỐC (gọi trước prepare_image vì hàm đó xóa EXIF)."""
    info = {"taken_at": None, "gps": exif_gps(raw), "software": ""}
    try:
        exif = Image.open(BytesIO(raw)).getexif()
        sub = exif.get_ifd(0x8769) if hasattr(exif, "get_ifd") else {}
        text = sub.get(36867) or sub.get(36868) or exif.get(306)
        offset = sub.get(36880) or sub.get(36881)
        info["software"] = str(exif.get(305) or "")
        info["taken_at"] = _parse_exif_time(text, offset) if text else None
    except Exception:
        pass
    return info


def _common_flags(info, now):
    flags = []
    taken = info.get("taken_at")
    if taken and (taken - now).total_seconds() > 3600:
        flags.append("giờ trong ảnh nằm ở tương lai (nghi chỉnh giờ máy)")
    software = (info.get("software") or "").lower()
    if any(k in software for k in _EDIT_SOFTWARE):
        flags.append("ảnh có dấu hiệu đã qua phần mềm chỉnh sửa")
    return flags


def report_photo_flags(info, lat, lng, now=None):
    """Cờ nghi vấn cho ảnh báo cáo của người dân. Danh sách rỗng = bình thường."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    flags = _common_flags(info, now)
    taken = info.get("taken_at")
    if taken:
        age_h = (now - taken).total_seconds() / 3600
        if age_h > REPORT_PHOTO_MAX_AGE_HOURS:
            flags.append(f"ảnh được chụp cách đây khoảng {int(age_h // 24)} ngày")
    gps = info.get("gps")
    if gps and lat is not None and lng is not None:
        dist = haversine_m(gps[0], gps[1], float(lat), float(lng))
        if dist > REPORT_GPS_TOLERANCE_M:
            flags.append(f"vị trí trong ảnh lệch khoảng {int(dist)} m so với điểm đã chọn")
    return flags


def cleanup_photo_flags(info, row, now=None):
    """Cờ nghi vấn cho ảnh sau khi dọn: phải chụp SAU khi nhận nhiệm vụ và đúng nơi."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    flags = _common_flags(info, now)
    taken = info.get("taken_at")
    claimed = parse_iso_datetime(row.get("claimed_at") or row.get("created_at"))
    if taken and claimed and taken < claimed - datetime.timedelta(minutes=CLEANUP_EARLY_TOLERANCE_MIN):
        flags.append("ảnh được chụp trước khi đội nhận nhiệm vụ")
    gps = info.get("gps")
    if gps and row.get("latitude") is not None and row.get("longitude") is not None:
        dist = haversine_m(gps[0], gps[1], float(row["latitude"]), float(row["longitude"]))
        if dist > CLEANUP_GPS_TOLERANCE_M:
            flags.append(f"ảnh sau dọn được chụp cách điểm rác khoảng {int(dist)} m")
    return flags
