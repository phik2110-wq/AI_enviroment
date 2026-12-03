"""Bảng xếp hạng tích điểm (tính trực tiếp từ bảng reports nên luôn đúng sau khi app khởi động lại)."""
from html import escape

import streamlit as st

from ..accounts import current_user
from ..reports import POINTS_PER_CLEANUP, POINTS_PER_REPORT, DAILY_SCORING_CAP, cached_all_reports, user_scores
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
    st.caption(
        f"Điểm tính theo tài khoản: mỗi báo cáo hợp lệ +{POINTS_PER_REPORT} điểm "
        f"(tối đa {DAILY_SCORING_CAP} báo cáo/ngày), mỗi nhiệm vụ đã dọn +{POINTS_PER_CLEANUP} điểm cho đội."
    )

    try:
        reports = cached_all_reports()
    except Exception as exc:
        st.error(f"Không tải được báo cáo từ Supabase: {exc}")
        return

    scores = user_scores(reports)
    team_totals = {}
    for report in reports:
        if str(report.get("status") or "") == "Đã dọn":
            team = str(report.get("assigned_team") or "Chưa ghi tên đội").strip() or "Chưa ghi tên đội"
            team_totals[team] = team_totals.get(team, 0) + POINTS_PER_CLEANUP

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1]["points"], kv[0]))
    users = [{"name": v["name"], "points": v["points"]} for _k, v in ranked]
    teams = sorted(({"name": n, "points": p} for n, p in team_totals.items()),
                   key=lambda x: (-x["points"], x["name"].casefold()))

    me = current_user()
    if me:
        position = next((i for i, (k, _v) in enumerate(ranked, 1) if k == me["username"].lower()), None)
        if position:
            st.success(f"Hạng của bạn: **#{position}** với {scores[me['username'].lower()]['points']:,} điểm")
        else:
            st.info("Bạn chưa có điểm. Hãy gửi báo cáo đầu tiên!")

    left, right = st.columns(2)
    with left:
        _render_ranking("Người dân", "👤", users, show_badge=True)
    with right:
        _render_ranking("Đội dọn dẹp", "🧹", teams)
