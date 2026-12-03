"""Giao diện chung: CSS, tiêu đề, thống kê, sidebar."""
import base64
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

from .logo_data import LOGO_B64
from .accounts import logout
from .nav import MENU_REPORT, NAV_GROUPS
from .reports import cached_status_rows, user_points
from .security import revoke_access
from .utils import badge_for
from .version import (
    APP_NAME, APP_VERSION, CHANGELOG, COPYRIGHT_OWNER, COPYRIGHT_YEAR, RELEASE_DATE,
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
    if st.session_state.get("admin_full_access") and (errors or review):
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
    st.markdown(
        f"""
        <div class="sidebar-user-card">
            <div class="sidebar-user-name">👤 {escape(user['display_name'])}</div>
            <div class="sidebar-user-meta">⭐ {points:,} điểm &nbsp;•&nbsp; {badge_for(points)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("🚪 Đăng xuất", key="logout_btn", use_container_width=True):
        logout()
        revoke_access()
        st.rerun()


def _render_group(title, subtitle, items, restricted):
    current = st.session_state.get("nav_page")
    if restricted:
        with st.expander(title, expanded=current in items):
            st.markdown(f'<div class="sidebar-group-sub">{subtitle}</div>', unsafe_allow_html=True)
            for item in items:
                _nav_button(item)
    else:
        st.markdown(f'<div class="sidebar-group-title">{title}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="sidebar-group-sub">{subtitle}</div>', unsafe_allow_html=True)
        for item in items:
            _nav_button(item)


def _sidebar_footer():
    st.markdown(
        f"""
        <div class="sidebar-footer">
            <b>{APP_NAME}</b><br>
            Phiên bản {APP_VERSION} • {RELEASE_DATE}<br>
            © {COPYRIGHT_YEAR} {escape(COPYRIGHT_OWNER)}. Bảo lưu mọi quyền.<br>
            <span class="sidebar-footer-tag">Clean City • Green Future</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("📝 Nhật ký cập nhật"):
        for version, date, notes in CHANGELOG:
            st.markdown(f"**v{version}**" + (f" — {date}" if date else ""))
            st.markdown("\n".join(f"- {n}" for n in notes))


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
            for title, subtitle, items, restricted in NAV_GROUPS:
                _render_group(title, subtitle, items, restricted)
        else:
            st.info("Đăng nhập hoặc đăng ký để sử dụng các chức năng.")

        _sidebar_footer()

    return st.session_state["nav_page"]
