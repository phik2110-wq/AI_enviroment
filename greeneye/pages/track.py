"""Tra cứu tiến độ báo cáo theo mã."""
import re

import streamlit as st

from ..db import sb_select, show_stored_image
from ..security import client_id, rate_limited
from ..utils import format_vn_time, report_code

STATUS_STEPS = ["Đang xử lý", "Đã duyệt", "Đang dọn", "Đã dọn"]
_COLS = "id,status,location,created_at,cleaned_at,image_path,cleanup_image_path"


def page_track():
    st.subheader("🔎 Tra cứu tiến độ báo cáo")
    st.caption("Nhập mã báo cáo bạn nhận được sau khi gửi (ví dụ QL-A1B2C3).")
    code = st.text_input("Mã báo cáo", placeholder="QL-A1B2C3", key="track_code").strip().upper()
    if not st.button("Tra cứu", type="primary", use_container_width=True, key="track_go") or not code:
        return
    if not re.fullmatch(r"QL-[0-9A-F]{6}", code):
        st.error("Mã không đúng định dạng (ví dụ QL-A1B2C3).")
        return
    blocked, wait = rate_limited(f"track|{client_id()}", 15, 600)
    if blocked:
        st.warning(f"Tra cứu quá nhanh, thử lại sau {wait // 60 + 1} phút.")
        return

    rows = []
    try:
        rows = sb_select("reports", {"select": _COLS, "code": f"eq.{code}", "limit": "1"})
    except Exception:
        pass  # chưa có cột code: dùng cách dò bên dưới
    if not rows:  # báo cáo cũ chưa có cột code
        rows = [r for r in sb_select("reports", {"select": _COLS, "limit": "2000"})
                if report_code(r["id"]) == code][:1]
    if not rows:
        st.error("Không tìm thấy báo cáo với mã này.")
        return

    r = rows[0]
    status = r.get("status") or ""
    st.markdown(f"**Gửi lúc:** {format_vn_time(r.get('created_at'))}")
    st.markdown(f"**Vị trí:** {r.get('location') or 'Chưa có'}")
    if status in STATUS_STEPS:
        st.progress((STATUS_STEPS.index(status) + 1) / len(STATUS_STEPS), text=f"Trạng thái: {status}")
    else:
        notes = {
            "Spam/Từ chối": "Báo cáo chưa được chấp nhận (chưa thấy rác rõ ràng trong ảnh).",
            "Cần xem lại": "Nhân viên đang xem lại ảnh của bạn.",
            "Lỗi AI": "Hệ thống đang thử phân tích lại.",
        }
        st.info(notes.get(status, status))
    if status == "Đã dọn":
        st.success(f"✅ Đã dọn xong lúc {format_vn_time(r.get('cleaned_at'), with_ago=False)}")
        show_stored_image(r.get("cleanup_image_path"), "Ảnh sau khi dọn")
