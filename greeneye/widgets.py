"""Thành phần giao diện dùng chung (HTML nhỏ): tiêu đề trang, ô số liệu."""
from html import escape

import streamlit as st


def page_banner(icon, title, subtitle=""):
    sub = f'<div class="page-banner-sub">{escape(subtitle)}</div>' if subtitle else ""
    st.markdown(
        '<div class="page-banner">'
        f'<div class="page-banner-icon">{icon}</div>'
        f'<div><div class="page-banner-title">{escape(title)}</div>{sub}</div></div>',
        unsafe_allow_html=True,
    )


def stat_html(icon, number, label):
    return (f'<div class="p-stat"><div class="p-stat-icon">{icon}</div>'
            f'<div class="p-stat-num">{escape(str(number))}</div>'
            f'<div class="p-stat-label">{escape(label)}</div></div>')


def stat_cards(items):
    """items: [(icon, số, nhãn), ...]"""
    st.markdown('<div class="profile-stats">' + "".join(stat_html(*i) for i in items) + "</div>",
                unsafe_allow_html=True)
