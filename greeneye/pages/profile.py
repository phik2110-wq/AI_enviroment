"""Trang tài khoản & điểm của tôi."""
import datetime
from html import escape

import streamlit as st

from ..accounts import ROLE_ICONS, ROLE_LABELS, change_password, claim_admin
from ..reports import (
    DAILY_SCORING_CAP, POINTS_PER_CLEANUP, POINTS_PER_REPORT, SCORING_STATUSES,
    cached_all_reports, cached_user_reports, user_scores,
)
from ..utils import BADGES, VN_TZ, badge_for, format_vn_time, parse_iso_datetime, report_code
from ..widgets import stat_cards

_PILL = {
    "Đã duyệt": ("pill-ok", "✅"), "Đã dọn": ("pill-ok", "🧹"),
    "Đang dọn": ("pill-work", "🚧"), "Cần xem lại": ("pill-work", "🔎"), "Chờ xác minh dọn": ("pill-work", "🧐"),
    "Đang xử lý": ("pill-wait", "⏳"), "Lỗi AI": ("pill-wait", "⚙️"),
    "Spam/Từ chối": ("pill-bad", "🚫"),
}


def _report_item(r):
    code = escape(r.get("code") or report_code(r["id"]))
    status = str(r.get("status") or "Chưa rõ")
    css, icon = _PILL.get(status, ("pill-wait", "•"))
    place = escape(str(r.get("location") or "Chưa có vị trí"))
    return (
        '<div class="report-item"><div class="report-item-main">'
        f'<div class="report-item-code">📋 #{code}</div>'
        f'<div class="report-item-meta">🕒 {escape(format_vn_time(r.get("created_at")))} • 📍 {place}</div>'
        f'</div><span class="pill {css}">{icon} {escape(status)}</span></div>'
    )


def page_profile(user):
    st.subheader("🏅 Tài khoản & điểm của tôi")

    uname = user["username"].lower()
    reports = cached_user_reports(uname)
    mine = user_scores(reports).get(uname, {"points": 0, "reports": 0})
    points = mine["points"]

    # Hạng trong bảng xếp hạng chung
    ranked = sorted(user_scores(cached_all_reports()).items(), key=lambda kv: (-kv[1]["points"], kv[0]))
    rank = next((i for i, (k, _v) in enumerate(ranked, 1) if k == uname), None)

    # Số báo cáo được tính điểm hôm nay
    today = datetime.datetime.now(VN_TZ).date()
    today_count = 0
    for r in reports:
        dt = parse_iso_datetime(r.get("created_at"))
        if dt and r.get("status") in SCORING_STATUSES and dt.astimezone(VN_TZ).date() == today:
            today_count += 1

    name = escape(user["display_name"])
    initial = escape(user["display_name"][:1].upper() or "?")
    st.markdown(
        '<div class="profile-hero">'
        f'<div class="profile-avatar">{initial}</div>'
        f'<div><div class="profile-name">{name}</div>'
        f'<div class="profile-user">@{escape(uname)}</div>'
        f'<span class="profile-badge">{escape(badge_for(points))}</span>'
        + (f' <span class="profile-badge profile-role">{ROLE_ICONS[user["role"]]} {escape(ROLE_LABELS[user["role"]])}</span>'
           if user.get("role", "user") != "user" else "")
        + '</div></div>',
        unsafe_allow_html=True,
    )

    stat_cards([
        ("⭐", f"{points:,}", "Tổng điểm"),
        ("✅", mine["reports"], "Báo cáo hợp lệ"),
        ("🏆", f"#{rank}" if rank else "—", "Hạng của bạn"),
        ("📅", f"{min(today_count, DAILY_SCORING_CAP)}/{DAILY_SCORING_CAP}", "Tính điểm hôm nay"),
    ])

    # Tiến độ lên danh hiệu + dãy huy hiệu
    nxt = next(((need, label) for need, _i, label in BADGES if points < need), None)
    if nxt:
        pct = int(min(points / nxt[0], 1.0) * 100)
        text = f"Còn <b>{nxt[0] - points}</b> điểm để đạt <b>{escape(nxt[1])}</b>"
    else:
        pct, text = 100, "Bạn đã đạt danh hiệu cao nhất 💎"
    chips = "".join(
        f'<div class="badge-chip{" done" if points >= need else ""}">'
        f'<span class="badge-chip-icon">{icon}</span>{escape(label)}<br>{need}+ điểm</div>'
        for need, icon, label in BADGES
    )
    st.markdown(
        '<div class="profile-card"><div class="profile-card-title">🎯 Tiến độ danh hiệu</div>'
        f'<div class="profile-progress-bar"><div class="profile-progress-fill" style="width:{pct}%"></div></div>'
        f'<div class="profile-progress-text">{text}</div>'
        f'<div class="badge-row">{chips}</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="profile-card"><div class="profile-card-title">📖 Cách tính điểm</div>'
        '<ul class="rule-list">'
        f'<li>Mỗi báo cáo hợp lệ được duyệt: <b>+{POINTS_PER_REPORT} điểm</b></li>'
        f'<li>Mỗi ngày tính điểm tối đa <b>{DAILY_SCORING_CAP}</b> báo cáo</li>'
        f'<li>Đội dọn dẹp hoàn thành một nhiệm vụ: +{POINTS_PER_CLEANUP} điểm cho đội</li>'
        '<li>Ảnh trùng hoặc báo cáo sai sự thật sẽ không được tính điểm</li>'
        '</ul></div>',
        unsafe_allow_html=True,
    )

    st.markdown("### 📋 Báo cáo gần đây của tôi")
    if not reports:
        st.info("Bạn chưa gửi báo cáo nào. Vào mục 📷 Gửi báo cáo để bắt đầu tích điểm!")
    else:
        st.markdown("".join(_report_item(r) for r in reports[:20]), unsafe_allow_html=True)

    with st.expander("🔑 Đổi mật khẩu"):
        with st.form("change_pw_form"):
            old = st.text_input("Mật khẩu hiện tại", type="password")
            new = st.text_input("Mật khẩu mới", type="password")
            confirm = st.text_input("Nhập lại mật khẩu mới", type="password")
            go = st.form_submit_button("Đổi mật khẩu", use_container_width=True)
        if go:
            ok, message = change_password(user, old, new, confirm)
            (st.success if ok else st.error)(message)

    if user.get("role") != "admin":
        with st.expander("🔐 Dành cho chủ hệ thống"):
            st.caption("Nhập mã bí mật ADMIN_PIN (đặt trong Streamlit Secrets) để kích hoạt quyền quản trị cho tài khoản này.")
            with st.form("claim_admin_form"):
                code = st.text_input("Mã bí mật", type="password")
                go = st.form_submit_button("Kích hoạt quyền quản trị", use_container_width=True)
            if go:
                ok, message = claim_admin(user, code)
                if ok:
                    st.success(message)
                    st.rerun()
                st.error(message)
