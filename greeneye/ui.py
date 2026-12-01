"""Giao diện chung: CSS, tiêu đề, thống kê, sidebar."""
import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st

from .logo_data import LOGO_B64
from .nav import MENU_ADMIN, MENU_REPORT, NAV_GROUPS
from .reports import cached_status_rows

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


def sidebar_menu():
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

        for title, items in NAV_GROUPS:
            st.markdown(f'<div class="sidebar-group-title">{title}</div>', unsafe_allow_html=True)
            for item in items:
                _nav_button(item)

        st.markdown(
            """
            <div class="sidebar-group-title">ℹ️ Hệ thống</div>
            <div class="sidebar-info" style="margin-top:0;">
                <b>🤖 AI Vision</b><br>
                Tự động phân tích ảnh ngay sau khi gửi.<br><br>
                <b>💬 Chat AI</b><br>
                Hỏi đáp cách phân loại và xử lý các loại rác.<br><br>
                <b>🗺️ Bản đồ</b><br>
                Hiển thị vị trí báo cáo và nhiệm vụ dọn dẹp.<br><br>
                <b>🔒 Bảo vệ dữ liệu</b><br>
                Báo cáo Spam tự động xóa sau 7 ngày.
            </div>

            <div class="sidebar-info" style="text-align:center; margin-top:10px;">
                <b>URBAN GREENEYE</b><br>
                Clean City • Green Future
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="sidebar-group-title">🔐 Quản trị</div>', unsafe_allow_html=True)
        _nav_button(MENU_ADMIN)

    return st.session_state["nav_page"]
