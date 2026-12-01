"""Kiểm duyệt: báo cáo cần xem lại và Spam/Từ chối."""
import json

import streamlit as st

from ..db import sb_update, show_stored_image
from ..reports import delete_report, get_reports, mark_ai_feedback, process_report_ai
from ..security import log_action, pin_gate
from ..config import SPAM_RETENTION_DAYS
from ..utils import format_vn_time, report_code


def page_spam():
    st.subheader("🛡️ Báo cáo Spam & Xóa")
    if not pin_gate("staff_unlocked", "PIN nhân viên", "kiểm duyệt"):
        return

    if st.session_state.get("admin_full_access", False):
        st.caption("🔐 Bạn đang truy cập bằng quyền quản trị toàn quyền.")

    review_rows = get_reports("Cần xem lại")
    if review_rows:
        st.markdown("### 🔎 Cần nhân viên xem lại")
        st.caption("AI chưa chắc chắn về các ảnh này. Hãy xem ảnh rồi quyết định.")
        for row in review_rows:
            with st.container(border=True):
                st.write(f"**Mã:** #{report_code(row['id'])}  •  🕒 {format_vn_time(row['created_at'])}")
                st.write(f"**Người gửi:** {row['reporter_name']}")
                if row.get("ai_result"):
                    st.write(f"🤖 {row['ai_result']}")
                if not show_stored_image(row.get("image_path")):
                    st.caption("Không tải được ảnh.")
                if st.button("✅ Đây là rác, duyệt", key=f"rv_ok_{row['id']}", use_container_width=True):
                    sb_update("reports", {"id": row["id"]}, {"status": "Đã duyệt"})
                    mark_ai_feedback(row["id"], True)
                    log_action("duyệt (cần xem lại)", row["id"])
                    st.rerun()
                if st.button("🚫 Không phải rác, từ chối", key=f"rv_no_{row['id']}", use_container_width=True):
                    sb_update("reports", {"id": row["id"]}, {"status": "Spam/Từ chối"})
                    mark_ai_feedback(row["id"], False)
                    log_action("từ chối (cần xem lại)", row["id"])
                    st.rerun()
                if st.button("🗑️ Xóa báo cáo này", key=f"rv_del_{row['id']}", use_container_width=True):
                    delete_report(row["id"])
                    st.rerun()
        st.markdown("---")

    rows = get_reports("Spam/Từ chối")
    st.caption(
        f"Báo cáo Spam/Từ chối sẽ tự động xóa sau {SPAM_RETENTION_DAYS} ngày, gồm cả ảnh và dữ liệu."
    )
    if not rows:
        st.success("Không có báo cáo Spam.")
        return

    if st.button("🗑️ Xóa toàn bộ Spam ngay", type="secondary"):
        for row in rows:
            delete_report(row["id"])
        log_action("xóa toàn bộ spam", "", f"{len(rows)} báo cáo")
        st.success("Đã xóa toàn bộ Spam.")
        st.rerun()

    if st.button("🤖 Cho AI phân tích lại các báo cáo này (tối đa 5)", use_container_width=True, key="reanalyze_spam"):
        with st.spinner("AI đang phân tích lại..."):
            for row in rows[:5]:
                process_report_ai(row["id"])
        st.rerun()

    for row in rows:
        with st.container(border=True):
            st.write(f"**ID:** {row['id']}")
            st.write(f"**Người gửi:** {row['reporter_name']}")
            st.write(f"**Gửi lúc:** {format_vn_time(row['created_at'])}")
            if row.get("ai_result"):
                st.write(f"🤖 {row['ai_result']}")
            if row.get("ai_raw_json"):
                try:
                    ai = json.loads(row["ai_raw_json"])
                    if ai.get("spam_reason"):
                        st.warning(f"**Lý do AI:** {ai['spam_reason']}")
                except Exception:
                    pass
            if not show_stored_image(row.get("image_path")):
                st.caption("Không tải được ảnh.")

            btn_cols = st.columns(2)
            with btn_cols[0]:
                if st.button("✅ Đây là rác thật, duyệt lại", key=f"approve_spam_{row['id']}", use_container_width=True):
                    sb_update("reports", {"id": row["id"]}, {"status": "Đã duyệt"})
                    mark_ai_feedback(row["id"], False)
                    log_action("duyệt lại từ spam", row["id"])
                    st.rerun()
            with btn_cols[1]:
                if st.button("🗑️ Xóa báo cáo này", key=f"delete_spam_{row['id']}", use_container_width=True):
                    delete_report(row["id"])
                    st.rerun()
