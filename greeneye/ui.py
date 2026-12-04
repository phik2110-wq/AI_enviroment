"""Giao diện chung: CSS, tiêu đề, thống kê, sidebar."""
import base64
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

from .logo_data import LOGO_B64
from .accounts import ROLE_ICONS, ROLE_LABELS, ROLE_ORDER, has_role, logout
from .nav import MENU_MIN_ROLE, MENU_REPORT, NAV_GROUPS
from .reports import cached_status_rows, user_points
from .utils import badge_for, badge_progress
from .version import (
    APP_NAME, APP_VERSION, CHANGELOG, COPYRIGHT_NOTE, COPYRIGHT_OWNER, COPYRIGHT_YEAR, RELEASE_DATE,
)

ROOT = Path(__file__).resolve().parent.parent
CSS_PATH = ROOT / "assets" / "style.css"
LOGO_PATH = ROOT / "logo.png"


@lru_cache(maxsize=1)
def _css_text():
    return CSS_PATH.read_text(encoding="utf-8")


def inject_css():
    st.markdown(f"<style>\n{_css_text()}\n</style>", unsafe_allow_html=True)


def show_header():
    st.markdown(
        """
        <div class="hero">
            <h1>🌱 Urban GreenEye AI</h1>
            <p>Clean City • Green Future — AI tự động phát hiện và xử lý phản ánh rác thải.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def show_stats():
    rows = cached_status_rows()
    count = lambda name: sum(1 for row in rows if row.get("status") == name)
    stats = [
        ("📋", len(rows), "Tổng báo cáo"),
        ("🤖", count("Đã duyệt"), "AI xác nhận"),
        ("⏳", count("Đang xử lý"), "Đang xử lý"),
        ("🧹", count("Đã dọn"), "Đã dọn"),
    ]
    cards = "".join(
        f'<div class="stat-card"><div class="stat-icon">{icon}</div>'
        f'<div class="stat-number">{number}</div><div class="stat-label">{label}</div></div>'
        for icon, number, label in stats
    )
    st.markdown(f'<div class="stats-grid">{cards}</div>', unsafe_allow_html=True)

    errors, review = count("Lỗi AI"), count("Cần xem lại")
    if has_role("staff") and (errors or review):
        notes = []
        if errors:
            notes.append(f"⚠️ {errors} báo cáo lỗi AI (xem ở mục Quản trị)")
        if review:
            notes.append(f"🔎 {review} báo cáo cần xem lại (xem ở mục Kiểm duyệt)")
        st.caption("  •  ".join(notes))


@st.cache_data(show_spinner=False)
def logo_data_uri():
    """Ưu tiên logo.png cạnh app.py; nếu không thì dùng logo nhúng (nếu có)."""
    try:
        if LOGO_PATH.exists():
            return "data:image/png;base64," + base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    except Exception:
        pass
    return ("data:image/png;base64," + LOGO_B64) if LOGO_B64 else ""


def _nav_button(label):
    active = st.session_state.get("nav_page") == label
    if st.button(label, key=f"nav_{label}", use_container_width=True,
                 type="primary" if active else "secondary"):
        st.session_state["nav_page"] = label
        st.rerun()


def _sidebar_user_card(user):
    points = user_points(user["username"])
    pct, missing, nxt = badge_progress(points)
    hint = f"Còn {missing} điểm → {nxt}" if nxt else "Đã đạt danh hiệu cao nhất"
    st.markdown(
        '<div class="sidebar-user-card">'
        f'<div class="sidebar-user-name">👤 {escape(user["display_name"])}</div>'
        f'<div class="sidebar-user-meta">⭐ {points:,} điểm • {escape(badge_for(points))}</div>'
        + (f'<div class="sidebar-user-role">{ROLE_ICONS[user["role"]]} {escape(ROLE_LABELS[user["role"]])}</div>'
           if user.get("role", "user") != "user" else "")
        +
        f'<div class="mini-bar"><div class="mini-bar-fill" style="width:{pct}%"></div></div>'
        f'<div class="mini-bar-text">{escape(hint)}</div></div>',
        unsafe_allow_html=True,
    )
    if st.button("🚪 Đăng xuất", key="logout_btn", use_container_width=True):
        logout()
        st.rerun()


def _allowed(item, role):
    return ROLE_ORDER.get(role, 0) >= ROLE_ORDER[MENU_MIN_ROLE.get(item, "user")]


def _render_group(title, subtitle, items, accent, role):
    items = [i for i in items if _allowed(i, role)]
    if not items:
        return  # nhóm không có mục nào cho vai trò này thì ẩn luôn
    with st.container(border=True):
        st.markdown(
            f'<div class="grp-head grp-{accent}">{escape(title)}</div>'
            f'<div class="sidebar-group-sub">{escape(subtitle)}</div>',
            unsafe_allow_html=True,
        )
        for item in items:
            _nav_button(item)


def _sidebar_footer():
    """Khung thông tin cuối menu: phiên bản, nội dung cập nhật và bản quyền (một khối duy nhất)."""
    version, date, notes = CHANGELOG[0]
    news = "".join(f"<li>{escape(n)}</li>" for n in notes)
    older = ", ".join(f"v{escape(v)}" for v, _d, _n in CHANGELOG[1:])
    html = (
        '<div class="sidebar-footer">'
        f'<div class="sidebar-footer-title">🌱 {escape(APP_NAME)}</div>'
        f'<div class="sidebar-footer-ver">Phiên bản {escape(APP_VERSION)} • {escape(RELEASE_DATE)}</div>'
        f'<div class="sidebar-footer-head">✨ Có gì mới ở v{escape(version)}</div>'
        f'<ul class="sidebar-footer-list">{news}</ul>'
        + (f'<div class="sidebar-footer-prev">Các bản trước: {older}</div>' if older else "") +
        '<div class="sidebar-footer-line"></div>'
        f'<div>© {escape(COPYRIGHT_YEAR)} {escape(COPYRIGHT_OWNER)}. Bảo lưu mọi quyền.</div>'
        f'<div class="sidebar-footer-note">{escape(COPYRIGHT_NOTE)}</div>'
        '<div class="sidebar-footer-tag">Clean City • Green Future</div>'
        '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def sidebar_menu(user=None):
    """Vẽ sidebar. Chưa đăng nhập (user=None) chỉ hiện thương hiệu và phần chân trang."""
    if st.session_state.get("nav_page") is None:
        st.session_state["nav_page"] = MENU_REPORT

    logo_uri = logo_data_uri()
    logo_html = (
        f'<img class="sidebar-logo-img" src="{logo_uri}" alt="Urban GreenEye AI">'
        if logo_uri else '<div class="sidebar-logo">UG</div>'
    )

    with st.sidebar:
        st.markdown(
            f"""
            <div class="sidebar-brand">
                <div class="sidebar-brand-row">
                    {logo_html}
                    <div>
                        <div class="sidebar-brand-title">Urban GreenEye AI</div>
                        <div class="sidebar-brand-sub">Mắt Xanh Đô Thị</div>
                    </div>
                </div>
            </div>

            <div class="sidebar-live">
                <span class="sidebar-live-dot"></span>
                Hệ thống AI đang hoạt động
            </div>
            """,
            unsafe_allow_html=True,
        )

        if user:
            _sidebar_user_card(user)
            for title, subtitle, items, _restricted, accent in NAV_GROUPS:
                _render_group(title, subtitle, items, accent, user.get("role", "user"))
        else:
            st.info("Đăng nhập hoặc đăng ký để sử dụng các chức năng.")

        _sidebar_footer()

    return st.session_state["nav_page"]
