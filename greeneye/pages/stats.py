"""Thống kê, biểu đồ và xuất Excel."""
from io import BytesIO

import streamlit as st

from ..reports import get_reports
from ..accounts import current_user, role_gate
from ..security import log_action
from ..widgets import page_banner, stat_cards


def page_stats():
    page_banner("📈", "Thống kê & xuất báo cáo", "Số liệu tổng hợp, biểu đồ và tải Excel")
    if not role_gate("cleaner", "thống kê"):
        return

    try:
        import pandas as pd
    except ImportError:
        st.error("Thiếu thư viện pandas. Hãy thêm `pandas` và `openpyxl` vào requirements.txt.")
        return

    rows = get_reports()
    if not rows:
        st.info("Chưa có dữ liệu.")
        return

    df = pd.DataFrame(rows)
    df["created"] = pd.to_datetime(df["created_at"], utc=True, errors="coerce").dt.tz_convert("Asia/Ho_Chi_Minh")

    period = st.selectbox("Khoảng thời gian", ["7 ngày", "30 ngày", "Tất cả"], index=1)
    if period != "Tất cả":
        days = 7 if period.startswith("7") else 30
        df = df[df["created"] >= pd.Timestamp.now(tz="Asia/Ho_Chi_Minh") - pd.Timedelta(days=days)]
    if df.empty:
        st.info("Không có báo cáo trong khoảng này.")
        return

    hours_text = "—"
    done = df[df["status"] == "Đã dọn"]
    if not done.empty and "cleaned_at" in done:
        cleaned = pd.to_datetime(done["cleaned_at"], utc=True, errors="coerce").dt.tz_convert("Asia/Ho_Chi_Minh")
        hours = (cleaned - done["created"]).dt.total_seconds().mean() / 3600
        hours_text = f"{hours:.1f} giờ" if hours == hours else "—"
    cards = [
        ("📋", len(df), "Tổng báo cáo"),
        ("🧹", int((df["status"] == "Đã dọn").sum()), "Đã dọn"),
        ("⏱️", hours_text, "TB thời gian xử lý"),
    ]
    if "ai_feedback" in df and df["ai_feedback"].notna().any():
        fb = df["ai_feedback"].value_counts()
        cards.append(("🤖", f"{fb.get('dung', 0) / int(fb.sum()):.0%}", "AI đúng (nhân viên kiểm)"))
    else:
        cards.append(("🤖", "—", "AI đúng (chưa có dữ liệu)"))
    stat_cards(cards)

    st.markdown("**Báo cáo theo ngày**")
    st.bar_chart(df.groupby(df["created"].dt.date).size())

    if "waste_category" in df:
        st.markdown("**Theo loại rác**")
        cat = df["waste_category"].fillna("Chưa phân loại").replace("", "Chưa phân loại")
        st.bar_chart(cat.value_counts())

    st.markdown("**Theo trạng thái**")
    st.bar_chart(df["status"].value_counts())

    cols = [c for c in ["code", "created", "reporter_name", "location", "status", "waste_category",
                        "urgency", "assigned_team", "cleaned_at", "description"] if c in df.columns]
    out = df[cols].copy()
    out["created"] = out["created"].dt.tz_localize(None)

    buf = BytesIO()
    try:
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            out.to_excel(writer, index=False, sheet_name="Báo cáo")
    except ImportError:
        st.warning("Thiếu thư viện openpyxl nên chưa xuất được Excel. Thêm `openpyxl` vào requirements.txt.")
        return
    if st.download_button(
        "⬇️ Tải Excel", buf.getvalue(), "bao_cao_greeneye.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True,
    ):
        log_action("xuất Excel", period)
