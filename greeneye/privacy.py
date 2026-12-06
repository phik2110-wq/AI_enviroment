"""Tự động làm mờ khuôn mặt (vùng đầu người) và biển số xe (vùng đuôi xe) trong ảnh trước khi lưu.

Dùng mô hình phát hiện vật thể của Cloudflare Workers AI (người, xe), rồi làm mờ bằng Pillow.
Nếu không phát hiện được (lỗi mạng, chưa cấu hình) thì giữ ảnh gốc và ghi chú vào báo cáo.
"""
import requests
from io import BytesIO

from PIL import Image, ImageFilter

from . import config as cfg
from .ai_vision import cloudflare_configured

DETECT_MODEL = "@cf/facebook/detr-resnet-50"
VEHICLE_LABELS = {"car", "motorcycle", "truck", "bus"}
MIN_SCORE = 0.5


def _detect_url():
    return f"https://api.cloudflare.com/client/v4/accounts/{cfg.CF_ACCOUNT_ID}/ai/run/{DETECT_MODEL}"


def detect_objects(image_bytes: bytes):
    response = requests.post(
        _detect_url(),
        headers={"Authorization": f"Bearer {cfg.CF_AUTH_TOKEN}", "Content-Type": "application/octet-stream"},
        data=image_bytes,
        timeout=(10, 40),
    )
    data = response.json()
    if not response.ok or not data.get("success"):
        raise RuntimeError(f"Cloudflare detect HTTP {response.status_code}")
    return data.get("result") or []


def _box(detection):
    b = detection.get("box") or detection.get("bbox")
    try:
        if isinstance(b, dict):
            return float(b["xmin"]), float(b["ymin"]), float(b["xmax"]), float(b["ymax"])
        if isinstance(b, (list, tuple)) and len(b) == 4:
            return tuple(float(v) for v in b)
    except (KeyError, TypeError, ValueError):
        pass
    return None


def plan_blur_regions(detections, size):
    """Từ kết quả phát hiện -> các vùng cần làm mờ. Trả (vùng, số người, số xe)."""
    width, height = size
    regions, people, vehicles = [], 0, 0
    for d in detections or []:
        label = str(d.get("label", "")).lower()
        try:
            score = float(d.get("score", 0) or 0)
        except (TypeError, ValueError):
            continue
        box = _box(d)
        if score < MIN_SCORE or not box:
            continue
        x1, y1, x2, y2 = box
        if max(x1, y1, x2, y2) <= 1.5:  # toạ độ chuẩn hóa 0..1
            x1, x2, y1, y2 = x1 * width, x2 * width, y1 * height, y2 * height
        w, h = x2 - x1, y2 - y1
        if w <= 0 or h <= 0:
            continue
        if label == "person":
            people += 1
            if w > h * 1.1 or h < height * 0.12:  # người nằm ngang hoặc quá nhỏ: làm mờ cả người
                region = (x1, y1, x2, y2)
            else:  # vùng đầu: 32% phía trên, chừa mép hai bên
                region = (x1 + 0.1 * w, y1, x2 - 0.1 * w, y1 + 0.32 * h)
        elif label in VEHICLE_LABELS:
            vehicles += 1  # biển số nằm ở phần dưới thân xe
            region = (x1 + 0.12 * w, y1 + 0.6 * h, x2 - 0.12 * w, y2)
        else:
            continue
        rx1, ry1 = max(0, int(region[0])), max(0, int(region[1]))
        rx2, ry2 = min(width, int(region[2])), min(height, int(region[3]))
        if rx2 - rx1 >= 4 and ry2 - ry1 >= 4:
            regions.append((rx1, ry1, rx2, ry2))
    return regions, people, vehicles


def blur_regions(image, regions):
    """Làm mờ không hồi phục được: ghép ô vuông thô rồi làm nhòe."""
    for x1, y1, x2, y2 in regions:
        crop = image.crop((x1, y1, x2, y2))
        w, h = crop.size
        block = max(6, min(w, h) // 4)
        small = crop.resize((max(1, w // block), max(1, h // block)), Image.BILINEAR)
        image.paste(small.resize((w, h), Image.NEAREST).filter(ImageFilter.GaussianBlur(2)), (x1, y1))
    return image


def anonymize_image(image_bytes: bytes):
    """Trả (ảnh_đã_xử_lý, ghi_chú). Ghi chú: da_lam_mo:2nguoi,1xe | khong_phat_hien | loi_phat_hien | chua_cau_hinh."""
    if not cloudflare_configured():
        return image_bytes, "chua_cau_hinh"
    try:
        image = Image.open(BytesIO(image_bytes)).convert("RGB")
        regions, people, vehicles = plan_blur_regions(detect_objects(image_bytes), image.size)
        if not regions:
            return image_bytes, "khong_phat_hien"
        out = BytesIO()
        blur_regions(image, regions).save(out, format="JPEG", quality=84, optimize=True)
        return out.getvalue(), f"da_lam_mo:{people}nguoi,{vehicles}xe"
    except Exception:
        return image_bytes, "loi_phat_hien"
