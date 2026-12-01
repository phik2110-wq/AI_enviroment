"""Bảng xếp hạng tích điểm (tính trực tiếp từ bảng reports nên luôn đúng sau khi app khởi động lại)."""
from html import escape

import streamlit as st

from ..reports import cached_all_reports
from ..utils import badge_for

VALID_STATUSES = {"Đã duyệt", "Đang dọn", "Đã dọn"}


def _render_ranking(title, icon, rows, show_badge=False):
    st.markdown(
        f"<div class='ranking-panel'><div class='ranking-panel-title'>{icon} {title}</div>"
        f"<div class='ranking-panel-sub'>Top {min(len(rows), 10)} thành tích cao nhất</div></div>",
        unsafe_allow_html=True,
    )
    if not rows:
        st.info("Chưa có dữ liệu điểm.")
        return
    medals = ["🥇", "🥈", "🥉"]
    for index, row in enumerate(rows[:10], 1):
        medal = medals[index - 1] if index <= 3 else f"<span class='rank-number'>{index}</span>"
        name = escape(str(row.get("name") or "Không tên"))
        points = int(row.get("points") or 0)
        badge = f"<br><small>{badge_for(points)}</small>" if show_badge else ""
        st.markdown(
            f"<div class='ranking-row'><div class='ranking-rank'>{medal}</div>"
            f"<div class='ranking-name'>{name}{badge}</div>"
            f"<div class='ranking-points'>{points:,} <small>điểm</small></div></div>",
            unsafe_allow_html=True,
        )


def page_leaderboard():
    st.subheader("🏆 Bảng xếp hạng tích điểm")
    st.caption("Điểm được tính từ báo cáo đã lưu trên Supabase: mỗi báo cáo hợp lệ +5 điểm cho người gửi, mỗi nhiệm vụ đã dọn +10 điểm cho đội.")

    try:
        reports = cached_all_reports()
    except Exception as exc:
        st.error(f"Không tải được báo cáo từ Supabase: {exc}")
        return

    user_totals, team_totals = {}, {}
    for report in reports:
        status = str(report.get("status") or "")
        reporter = str(report.get("reporter_name") or "Ẩn danh").strip() or "Ẩn danh"
        if status in VALID_STATUSES:
            user_totals[reporter] = user_totals.get(reporter, 0) + 5
        if status == "Đã dọn":
            team = str(report.get("assigned_team") or "Chưa ghi tên đội").strip() or "Chưa ghi tên đội"
            team_totals[team] = team_totals.get(team, 0) + 10

    users = sorted(({"name": n, "points": p} for n, p in user_totals.items()),
                   key=lambda x: (-x["points"], x["name"].casefold()))
    teams = sorted(({"name": n, "points": p} for n, p in team_totals.items()),
                   key=lambda x: (-x["points"], x["name"].casefold()))

    left, right = st.columns(2)
    with left:
        _render_ranking("Người dân", "👤", users, show_badge=True)
    with right:
        _render_ranking("Đội dọn dẹp", "🧹", teams)
