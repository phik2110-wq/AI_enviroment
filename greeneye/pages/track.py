"""Tra cứu tiến độ báo cáo theo mã."""
import re
from html import escape

import streamlit as st

from ..db import sb_select, show_stored_image
from ..security import client_id, rate_limited
from ..utils import format_vn_time, report_code
from ..widgets import page_banner

# trạng thái -> bước hiện tại trên đường đi của báo cáo
STEPS = [("📨", "Đã gửi"), ("🤖", "AI duyệt"), ("🚧", "Đang dọn"), ("🧹", "Đã dọn")]
STATUS_TO_STEP = {"Đang xử lý": 0, "Lỗi AI": 0, "Đã duyệt": 1, "Đang dọn": 2, "Chờ xác minh dọn": 2, "Đã dọn": 3}
_COLS = "id,status,location,created_at,cleaned_at,image_path,cleanup_image_path"


def _steps_html(current):
    parts = []
    for i, (icon, label) in enumerate(STEPS):
        css = "done" if i < current else ("current" if i == current else "")
        parts.append(f'<div class="step {css}"><div class="step-dot">{icon}</div>{label}</div>')
    return '<div class="steps">' + "".join(parts) + "</div>"


def page_track():
    page_banner("🔎", "Tra cứu tiến độ báo cáo", "Nhập mã báo cáo bạn nhận được sau khi gửi")

    code = st.text_input("Mã báo cáo", placeholder="Ví dụ: QL-A1B2C3", key="track_code").strip().upper()
    if not st.button("🔍 Tra cứu", type="primary", use_container_width=True, key="track_go") or not code:
        st.markdown(
            '<div class="profile-card"><div class="profile-card-title">💡 Mã báo cáo ở đâu?</div>'
            '<ul class="rule-list"><li>Mã có dạng <b>QL-A1B2C3</b>, hiện ngay sau khi bạn gửi báo cáo</li>'
            '<li>Xem lại các mã của bạn ở mục <b>🏅 Tài khoản &amp; điểm của tôi</b></li></ul></div>',
            unsafe_allow_html=True,
        )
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
    st.markdown(
        '<div class="profile-card">'
        f'<div class="profile-card-title">📋 Báo cáo #{escape(code)}</div>'
        f'<div class="info-row"><span>🕒 Gửi lúc</span><b>{escape(format_vn_time(r.get("created_at")))}</b></div>'
        f'<div class="info-row"><span>📍 Vị trí</span><b>{escape(str(r.get("location") or "Chưa có"))}</b></div>'
        f'<div class="info-row"><span>📌 Trạng thái</span><b>{escape(status or "Chưa rõ")}</b></div></div>',
        unsafe_allow_html=True,
    )

    if status in STATUS_TO_STEP:
        st.markdown('<div class="profile-card"><div class="profile-card-title">🚦 Tiến độ xử lý</div>'
                    + _steps_html(STATUS_TO_STEP[status]) + "</div>", unsafe_allow_html=True)
    else:
        notes = {
            "Spam/Từ chối": "Báo cáo chưa được chấp nhận (chưa thấy rác rõ ràng trong ảnh).",
            "Cần xem lại": "Nhân viên đang xem lại ảnh của bạn.",
        }
        st.info(notes.get(status, status))
    if status in ("Đang xử lý", "Đã duyệt", "Đang dọn"):
        st.caption("🌱 Đội dọn dẹp sẽ xử lý nhanh nhất có thể. Bạn có thể quay lại tra cứu bằng mã này bất cứ lúc nào.")
    if status == "Chờ xác minh dọn":
        st.info("Đội dọn dẹp đã báo dọn xong, đang chờ nhân viên xác minh.")
    if status == "Đã dọn":
        st.success(f"✅ Đã dọn xong lúc {format_vn_time(r.get('cleaned_at'), with_ago=False)}")
        show_stored_image(r.get("cleanup_image_path"), "Ảnh sau khi dọn")
