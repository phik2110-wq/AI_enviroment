"""Trang tài khoản & điểm của tôi."""
import streamlit as st

from ..accounts import change_password
from ..reports import (
    DAILY_SCORING_CAP, POINTS_PER_REPORT, cached_user_reports, user_scores,
)
from ..utils import badge_for, format_vn_time, report_code

_BADGE_STEPS = [(20, "🌿 Người giữ sạch"), (50, "🥇 Công dân tích cực"), (100, "💎 Chiến binh xanh")]


def page_profile(user):
    st.subheader("🏅 Tài khoản & điểm của tôi")

    reports = cached_user_reports(user["username"])
    score = user_scores(reports).get(user["username"].lower(), {"points": 0, "reports": 0})
    points = score["points"]

    st.markdown(f"### 👤 {user['display_name']}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Điểm", f"{points:,}")
    c2.metric("Báo cáo hợp lệ", score["reports"])
    c3.metric("Danh hiệu", badge_for(points))

    nxt = next(((need, name) for need, name in _BADGE_STEPS if points < need), None)
    if nxt:
        st.progress(min(points / nxt[0], 1.0), text=f"Còn {nxt[0] - points} điểm để đạt {nxt[1]}")
    else:
        st.success("Bạn đã đạt danh hiệu cao nhất 💎")

    st.caption(
        f"Mỗi báo cáo hợp lệ được duyệt: +{POINTS_PER_REPORT} điểm. "
        f"Mỗi ngày tính điểm tối đa {DAILY_SCORING_CAP} báo cáo."
    )

    st.markdown("### 📋 Báo cáo gần đây của tôi")
    if not reports:
        st.info("Bạn chưa gửi báo cáo nào.")
    for r in reports[:20]:
        code = r.get("code") or report_code(r["id"])
        with st.container(border=True):
            st.markdown(f"**#{code}** • {r.get('status') or 'Chưa rõ'}")
            st.caption(f"🕒 {format_vn_time(r.get('created_at'))}  •  📍 {r.get('location') or 'Chưa có'}")

    with st.expander("🔑 Đổi mật khẩu"):
        with st.form("change_pw_form"):
            old = st.text_input("Mật khẩu hiện tại", type="password")
            new = st.text_input("Mật khẩu mới", type="password")
            confirm = st.text_input("Nhập lại mật khẩu mới", type="password")
            go = st.form_submit_button("Đổi mật khẩu", use_container_width=True)
        if go:
            ok, message = change_password(user, old, new, confirm)
            (st.success if ok else st.error)(message)
