"""Danh sách báo cáo đã dọn."""
import streamlit as st

from ..db import show_stored_image
from ..maps import show_task_map
from ..reports import get_reports
from ..utils import format_vn_time


def page_completed():
    st.subheader("✅ Danh sách đã dọn")
    rows = get_reports("Đã dọn")
    if not rows:
        st.info("Chưa có nhiệm vụ nào hoàn thành.")
        return

    for row in rows:
        with st.container(border=True):
            cols = st.columns(2)
            with cols[0]:
                st.markdown("**Ảnh trước khi dọn**")
                if not show_stored_image(row.get("image_path"), "Ảnh trước khi dọn"):
                    st.caption("Không tải được ảnh trước khi dọn.")
            with cols[1]:
                st.markdown("**Ảnh sau khi dọn**")
                if not show_stored_image(row.get("cleanup_image_path"), "Ảnh sau khi dọn"):
                    st.caption("Không tải được ảnh sau khi dọn.")

            st.write(f"🕒 **Gửi lúc:** {format_vn_time(row.get('created_at'), with_ago=False)}")
            if row.get("cleaned_at"):
                st.write(f"✅ **Dọn xong lúc:** {format_vn_time(row.get('cleaned_at'), with_ago=False)}")
            st.write(f"📍 **Vị trí:** {row.get('location') or 'Chưa có'}")
            st.write(f"🧹 **Đội:** {row.get('assigned_team') or 'Chưa có'}")
            check = {"tu_dong_dat": "🤖 AI xác minh tự động", "nhan_vien_dat": "👮 Nhân viên xác minh"}.get(row.get("cleanup_check"))
            if check:
                st.write(f"🔍 **Xác minh:** {check}")
            st.write(f"📝 **Ghi chú:** {row.get('cleanup_note') or 'Không có'}")
            show_task_map(row)
