"""Kiểm duyệt: báo cáo cần xem lại và Spam/Từ chối."""
import json

import streamlit as st

from ..db import sb_update, sb_update_safe, show_stored_image, storage_delete
from ..reports import (
    add_team_points, delete_report, get_reports, mark_ai_feedback, notify_telegram, process_report_ai,
)
from ..accounts import current_user, role_gate
from ..security import log_action
from ..config import SPAM_RETENTION_DAYS
from ..utils import format_vn_time, report_code


def _cleanup_verification_section():
    rows = get_reports("Chờ xác minh dọn")
    if not rows:
        return
    st.markdown("### 🧐 Xác minh dọn dẹp")
    st.caption("Đội báo đã dọn nhưng AI hoặc kiểm tra ảnh chưa thể tự xác nhận. So sánh ảnh trước và sau rồi quyết định.")
    for row in rows:
        code = report_code(row["id"])
        try:
            detail = json.loads(row.get("cleanup_ai_json") or "{}")
        except Exception:
            detail = {}
        with st.container(border=True):
            st.markdown(f"**#{code}** • 👷 {row.get('assigned_team') or 'Chưa rõ'} • 📍 {row.get('location') or ''}")
            cols = st.columns(2)
            with cols[0]:
                st.caption("Ảnh trước khi dọn")
                show_stored_image(row.get("image_path"))
            with cols[1]:
                st.caption("Ảnh sau khi dọn")
                if not show_stored_image(row.get("cleanup_image_path")):
                    st.caption("Không tải được ảnh sau dọn.")
            for reason in detail.get("reasons") or ["Cần nhân viên xem lại"]:
                st.warning(reason)
            ai = detail.get("ai") or {}
            if ai.get("note"):
                st.caption(f"🤖 AI: {ai['note']}")
            if row.get("cleanup_note"):
                st.caption(f"📝 Ghi chú của đội: {row['cleanup_note']}")

            reason_text = st.text_input("Lý do (nếu trả về)", key=f"vf_reason_{row['id']}",
                                        placeholder="Ví dụ: Vẫn còn túi rác bên trái")
            c1, c2 = st.columns(2)
            if c1.button("✅ Đã sạch, xác nhận", key=f"vf_ok_{row['id']}", use_container_width=True):
                sb_update_safe("reports", {"id": row["id"]}, {"status": "Đã dọn", "cleanup_check": "nhan_vien_dat"},
                               optional_keys=("cleanup_check",))
                try:
                    add_team_points(row.get("assigned_team"), 10)
                except Exception:
                    pass
                log_action("xác minh dọn: đạt", row["id"])
                notify_telegram(f"✅ Đã dọn xong #{code} bởi {row.get('assigned_team') or 'đội dọn dẹp'} (nhân viên xác minh).")
                st.rerun()
            if c2.button("↩️ Chưa sạch, trả về đội", key=f"vf_no_{row['id']}", use_container_width=True):
                if row.get("cleanup_image_path"):
                    try:
                        storage_delete(row["cleanup_image_path"])
                    except Exception:
                        pass
                sb_update_safe(
                    "reports", {"id": row["id"]},
                    {"status": "Đang dọn", "cleanup_image_path": None, "cleanup_image_hash": None,
                     "cleanup_check": "tu_choi",
                     "cleanup_review_note": reason_text.strip() or "Chưa sạch hoặc ảnh không rõ"},
                    optional_keys=("cleanup_image_hash", "cleanup_check", "cleanup_review_note"),
                )
                log_action("xác minh dọn: trả về", row["id"], reason_text.strip())
                st.rerun()
    st.markdown("---")


def page_spam():
    st.subheader("🛡️ Báo cáo Spam & Xóa")
    if not role_gate("staff", "kiểm duyệt"):
        return

    _cleanup_verification_section()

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
