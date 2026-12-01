"""Xử lý ảnh: nén, mã hash chống trùng, đọc GPS trong EXIF."""
import base64
from io import BytesIO

from PIL import Image, ImageOps

from .config import MAX_IMAGE_MB


def prepare_image(image_bytes: bytes):
    if len(image_bytes) > MAX_IMAGE_MB * 1024 * 1024:
        raise ValueError(f"Ảnh vượt quá {MAX_IMAGE_MB} MB.")
    image = Image.open(BytesIO(image_bytes))
    image = ImageOps.exif_transpose(image).convert("RGB")
    max_side = 1400
    if max(image.size) > max_side:
        scale = max_side / max(image.size)
        image = image.resize((int(image.width * scale), int(image.height * scale)), Image.LANCZOS)
    output = BytesIO()
    image.save(output, format="JPEG", quality=84, optimize=True)
    return output.getvalue()


def image_to_data_uri(image_bytes: bytes):
    return "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode("utf-8")


def image_dhash(image_bytes: bytes):
    """Hash cảm quan 64 bit: ảnh gần giống nhau cho hash gần nhau."""
    im = Image.open(BytesIO(image_bytes)).convert("L").resize((9, 8), Image.LANCZOS)
    px, bits = list(im.getdata()), 0
    for r in range(8):
        for c in range(8):
            bits = (bits << 1) | int(px[r * 9 + c] > px[r * 9 + c + 1])
    return f"{bits:016x}"


def hash_distance(a: str, b: str):
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def exif_gps(image_bytes: bytes):
    """Đọc tọa độ trong EXIF ảnh GỐC (gọi trước prepare_image vì hàm đó xóa EXIF)."""
    try:
        gps = Image.open(BytesIO(image_bytes)).getexif().get_ifd(0x8825)
        if not gps or 2 not in gps or 4 not in gps:
            return None
        conv = lambda v: float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
        lat, lng = conv(gps[2]), conv(gps[4])
        return (-lat if gps.get(1) == "S" else lat), (-lng if gps.get(3) == "W" else lng)
    except Exception:
        return None
