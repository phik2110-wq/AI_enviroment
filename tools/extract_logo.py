"""Lấy logo nhúng (LOGO_B64) từ file app.py CŨ và lưu thành logo.png cạnh app.py mới.

Cách dùng (chạy một lần, trong thư mục dự án):
    python tools/extract_logo.py duong_dan/app_cu.py
"""
import base64
import re
import sys
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        sys.exit("Cách dùng: python tools/extract_logo.py duong_dan/app_cu.py")
    source = Path(sys.argv[1]).read_text(encoding="utf-8")
    match = re.search(r'LOGO_B64\s*=\s*"([A-Za-z0-9+/=]+)"', source)
    if not match:
        sys.exit("Không tìm thấy LOGO_B64 trong file đã chỉ định.")
    data = base64.b64decode(match.group(1))
    if not data.startswith(b"\x89PNG"):
        sys.exit("Dữ liệu giải mã không phải ảnh PNG.")
    out = Path(__file__).resolve().parent.parent / "logo.png"
    out.write_bytes(data)
    print(f"Đã lưu {out} ({len(data)} byte).")


if __name__ == "__main__":
    main()
