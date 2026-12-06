"""Trang gửi báo cáo của người dân."""
import uuid

import streamlit as st
from streamlit_folium import st_folium

from ..accounts import current_user
from ..config import DEFAULT_LAT, DEFAULT_LNG, MAX_IMAGE_MB, SERVICE_BOUNDS
from ..db import storage_delete, storage_upload
from ..images import exif_gps, image_dhash, prepare_image
from ..photo_checks import read_exif_info, report_photo_flags
from ..privacy import anonymize_image
from ..maps import make_base_map
from ..reports import (
    NEARBY_RADIUS_M, find_duplicate_image, find_nearby_open_report, insert_report,
    start_ai_analysis_in_background,
)
from ..security import client_id, rate_limited
from ..utils import looks_like_gibberish, report_code

try:
    from streamlit_js_eval import get_geolocation
except ImportError:  # thư viện tùy chọn
    get_geolocation = None

REPORT_LIMIT_PER_HOUR = 5


def in_service_area(lat, lng):
    a, b, c, d = SERVICE_BOUNDS
    return a <= lat <= b and c <= lng <= d


def submit_report(user, uploaded, description, location, latitude, longitude):
    """Kiểm tra chống spam/trùng, lưu ảnh + bản ghi rồi chạy AI nền."""
    if not in_service_area(latitude, longitude):
        st.error("📍 Vị trí nằm ngoài khu vực Biên Hòa / Đồng Nai. Vui lòng chọn lại trên bản đồ.")
        return
    blocked, wait = rate_limited(f"report|{client_id()}", REPORT_LIMIT_PER_HOUR, 3600)
    if blocked:
        st.error(f"⏳ Bạn đã gửi tối đa {REPORT_LIMIT_PER_HOUR} báo cáo/giờ. Thử lại sau {wait // 60 + 1} phút.")
        return

    try:
        raw = uploaded.getvalue()
        flags = report_photo_flags(read_exif_info(raw), latitude, longitude)
        prepared = prepare_image(raw)
        image_hash = image_dhash(prepared)

        dup = find_duplicate_image(image_hash)
        if dup:
            st.warning(f"♻️ Ảnh này đã được gửi trước đó (báo cáo #{dup.get('code') or report_code(dup['id'])}).")
            return
        near = find_nearby_open_report(latitude, longitude)
        if near:
            st.warning(
                f"📌 Đã có báo cáo chưa xử lý xong trong vòng {NEARBY_RADIUS_M} m "
                f"(#{near.get('code') or report_code(near['id'])}). Xem tiến độ ở mục 🔎 Tra cứu báo cáo."
            )
            return

        # Làm mờ khuôn mặt và biển số xe trước khi lưu ảnh (và trước khi gửi cho AI)
        prepared, privacy_note = anonymize_image(prepared)

        image_path = f"reports/{uuid.uuid4()}.jpg"
        storage_upload(prepared, image_path)
        try:
            # Chỉ sau khi ảnh đã nằm trên Storage bền vững mới ghi bản ghi DB.
            report_id = insert_report(
                reporter_name=user["display_name"],
                user_id=user["id"],
                reporter_username=user["username"],
                image_path=image_path,
                description=description.strip(),
                location=location.strip(),
                latitude=latitude,
                longitude=longitude,
                image_hash=image_hash,
                photo_flags=flags,
                privacy_note=privacy_note,
            )
        except Exception:
            try:
                storage_delete(image_path)
            except Exception:
                pass
            raise

        start_ai_analysis_in_background(report_id, prepared, flags)
        st.success(
            f"✅ Đã nhận báo cáo **#{report_code(report_id)}**! Hãy lưu mã này để tra cứu tiến độ "
            "ở mục 🔎 Tra cứu báo cáo. AI sẽ phân tích và chuyển cho đội dọn dẹp khi được duyệt."
        )
    except Exception as exc:
        st.error(f"❌ Không thể lưu báo cáo: {exc}")


def page_report():
    st.subheader("📷 Gửi báo cáo môi trường")
    st.caption("Vui lòng điền đầy đủ các mục có dấu * trước khi gửi.")

    with st.container(border=True):
        user = current_user()
        st.info(f"👤 Đang đăng nhập: **{user['display_name']}**. Báo cáo hợp lệ sẽ được cộng điểm vào tài khoản này.")
        uploaded = st.file_uploader(
            "Ảnh hiện trường *", type=["jpg", "jpeg", "png", "webp"],
            help=f"Tối đa {MAX_IMAGE_MB} MB.",
        )
        description = st.text_area("Mô tả *", placeholder="Ví dụ: Có nhiều túi rác bên lề đường...")

        st.markdown("### 📍 Chọn vị trí trên bản đồ *")
        st.caption("Bấm vào bản đồ để đánh dấu đúng vị trí có rác, hoặc dùng GPS điện thoại.")

        latitude = longitude = None

        if get_geolocation and st.checkbox("📡 Dùng GPS điện thoại của tôi", key="use_gps"):
            geo = get_geolocation()
            if geo and geo.get("coords"):
                latitude = geo["coords"].get("latitude")
                longitude = geo["coords"].get("longitude")
            else:
                st.caption("Đang chờ trình duyệt cho phép truy cập vị trí...")

        if latitude is None and uploaded:
            point = exif_gps(uploaded.getvalue())
            if point:
                latitude, longitude = point
                st.info("📷 Đã lấy vị trí từ thông tin ảnh. Bấm bản đồ nếu muốn chọn lại.")

        fmap = make_base_map([DEFAULT_LAT, DEFAULT_LNG], 12)
        map_result = st_folium(fmap, width=None, height=360,
                               returned_objects=["last_clicked"], key="citizen_location_map")
        if map_result and map_result.get("last_clicked"):
            latitude = map_result["last_clicked"].get("lat")
            longitude = map_result["last_clicked"].get("lng")

        if latitude is not None and longitude is not None:
            st.success(f"📍 Đã chọn: {latitude:.6f}, {longitude:.6f}")

        location = st.text_input("Địa chỉ / ghi chú vị trí *", placeholder="Ví dụ: Đường..., phường..., TP...")
        submit = st.button("🚀 Gửi báo cáo", type="primary", use_container_width=True)

    if not submit:
        return

    missing = []
    if not uploaded:
        missing.append("Ảnh hiện trường")
    if len(description.strip()) < 10 or looks_like_gibberish(description, 8):
        missing.append("Mô tả rõ ràng (ít nhất 10 ký tự, viết thành câu có nghĩa)")
    if latitude is None or longitude is None:
        missing.append("Vị trí trên bản đồ (bấm vào bản đồ để chọn)")
    if looks_like_gibberish(location, 5):
        missing.append("Địa chỉ / ghi chú vị trí (ghi rõ đường, phường...)")
    if missing:
        st.error("⚠️ Vui lòng điền đủ thông tin trước khi gửi. Còn thiếu:\n\n" + "\n".join(f"- {m}" for m in missing))
        return

    submit_report(user, uploaded, description, location, latitude, longitude)
