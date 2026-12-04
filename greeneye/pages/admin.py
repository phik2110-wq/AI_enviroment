"""Quản trị: cài đặt AI, báo cáo lỗi, phản ánh, reset, nhật ký."""
import streamlit as st

from ..accounts import (
    ROLE_ICONS, ROLE_LABELS, ROLE_ORDER, USERS_SQL_HINT, admin_reset_password, admin_set_active,
    admin_set_role, list_staff, role_gate,
)
from ..ai_vision import cloudflare_agree, cloudflare_configured
from ..config import CF_MODEL
from ..db import sb_delete, sb_select, storage_delete
from ..reports import PENDING_AI_GRACE_SECONDS, get_reports, process_report_ai
from ..security import log_action
from ..utils import format_vn_time, report_code
from .feedback import admin_feedback_section


def _roles_section():
    st.markdown("### 🔑 Phân quyền nhân sự")
    st.caption("Cấp vai trò cho từng tài khoản. Người dân chỉ cần có tài khoản, không cần cấp gì thêm.")
    try:
        staff = list_staff()
    except Exception:
        st.warning("Chưa có cột vai trò. Hãy chạy lại file `upgrade_schema.sql` trong Supabase.")
        return
    if staff:
        for r in staff:
            st.caption(f"{ROLE_ICONS.get(r['role'], '')} **{r.get('display_name')}** (@{r.get('username')}) • {ROLE_LABELS.get(r['role'])}")
    else:
        st.caption("Chưa có nhân sự nào ngoài người dân.")

    with st.form("admin_role_form"):
        uname = st.text_input("Tên đăng nhập cần cấp quyền")
        role = st.selectbox(
            "Vai trò", list(ROLE_ORDER), index=1,
            format_func=lambda r: f"{ROLE_ICONS[r]} {ROLE_LABELS[r]}",
        )
        go = st.form_submit_button("💾 Lưu vai trò", use_container_width=True)
    if go:
        if not uname.strip():
            st.error("Nhập tên đăng nhập.")
        else:
            try:
                ok, msg = admin_set_role(uname, role)
                (st.success if ok else st.error)(msg)
            except Exception as exc:
                st.error(f"Lỗi: {exc}")
    st.caption("Đội dọn dẹp: nhận và hoàn thành nhiệm vụ, xem thống kê. Nhân viên kiểm duyệt: thêm xử lý báo cáo Spam/xem lại. Quản trị viên: toàn quyền.")


def _accounts_section():
    st.markdown("### 👥 Quản lý tài khoản")
    try:
        rows = sb_select("app_users", {
            "select": "username,display_name,created_at,last_login_at,is_active",
            "order": "created_at.desc", "limit": "50"})
    except Exception:
        st.warning(USERS_SQL_HINT)
        return
    st.caption(f"{len(rows)} tài khoản gần nhất. Người quên mật khẩu sẽ nhờ quản trị viên đặt lại ở đây.")
    for r in rows[:15]:
        lock = "" if r.get("is_active") is not False else " 🔒 đã khóa"
        st.caption(f"👤 {r.get('display_name')} (@{r.get('username')}) • tạo {format_vn_time(r.get('created_at'), with_ago=False)}{lock}")

    with st.form("admin_reset_pw"):
        uname = st.text_input("Tên đăng nhập cần xử lý")
        new_pw = st.text_input("Mật khẩu tạm thời mới (để đặt lại)", type="password")
        c1, c2, c3 = st.columns(3)
        reset = c1.form_submit_button("🔑 Đặt lại mật khẩu", use_container_width=True)
        lock = c2.form_submit_button("🔒 Khóa", use_container_width=True)
        unlock = c3.form_submit_button("🔓 Mở khóa", use_container_width=True)
    if reset or lock or unlock:
        if not uname.strip():
            st.error("Nhập tên đăng nhập.")
        else:
            try:
                if reset:
                    ok, msg = admin_reset_password(uname, new_pw)
                else:
                    ok, msg = admin_set_active(uname, active=unlock)
                (st.success if ok else st.error)(msg)
            except Exception as exc:
                st.error(f"Lỗi: {exc}")


def _audit_log_section():
    st.markdown("### 📜 Nhật ký thao tác")
    try:
        rows = sb_select("audit_logs", {"select": "*", "order": "created_at.desc", "limit": "50"})
    except Exception:
        st.caption("Chưa có bảng `audit_logs`. Chạy file `upgrade_schema.sql` trong Supabase để bật nhật ký.")
        return
    if not rows:
        st.caption("Chưa có thao tác nào được ghi lại.")
        return
    for r in rows:
        st.caption(
            f"🕒 {format_vn_time(r.get('created_at'), with_ago=False)} • 👤 {r.get('actor')} • "
            f"**{r.get('action')}** {r.get('target') or ''} {r.get('detail') or ''}"
        )


def page_admin():
    st.subheader("⚙️ Reset & Cài đặt AI")
    if not role_gate("admin", "quản trị"):
        return

    st.success("👑 Bạn đang đăng nhập bằng quyền quản trị viên")

    if cloudflare_configured():
        st.success("🟢 Cloudflare Workers AI đã được cấu hình.")
    else:
        st.error("🔴 Chưa có CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_AUTH_TOKEN/CLOUDFLARE_API_TOKEN.")

    st.markdown("### 🤖 Model AI Vision")
    st.code(f"Model: {CF_MODEL}", language="text")

    st.markdown("### 🔐 Xác nhận model Cloudflare")
    if st.button("Tôi đã đọc và đồng ý điều khoản model → gửi agree", use_container_width=True):
        ok, message = cloudflare_agree()
        (st.success if ok else st.error)(message)

    st.markdown("### ⏳ Báo cáo đang chờ AI phân tích")
    waiting = get_reports("Đang xử lý")
    st.caption(
        f"{len(waiting)} báo cáo đang chờ. AI tự phân tích ở nền; báo cáo bị kẹt quá "
        f"{PENDING_AI_GRACE_SECONDS // 60} phút sẽ được tự nhặt lại."
    )
    for row in waiting[:10]:
        st.write(f"• #{report_code(row['id'])} · gửi {format_vn_time(row.get('created_at'))}")
    if waiting and st.button("🤖 Phân tích ngay các báo cáo đang chờ (tối đa 5)", use_container_width=True, key="run_pending_now"):
        with st.spinner("AI đang phân tích..."):
            for row in waiting[:5]:
                process_report_ai(row["id"])
        st.rerun()

    st.markdown("### 🔄 Báo cáo lỗi AI")
    errors = get_reports("Lỗi AI")
    if not errors:
        st.success("Không có báo cáo lỗi AI.")
    else:
        if st.button("🤖 Phân tích lại tất cả báo cáo lỗi (tối đa 5)", use_container_width=True, key="retry_all_errors"):
            with st.spinner("AI đang phân tích lại..."):
                for row in errors[:5]:
                    process_report_ai(row["id"])
            st.rerun()
        for row in errors:
            with st.container(border=True):
                st.write(f"**ID:** {row['id']}")
                st.error(row.get("ai_error") or "Lỗi không xác định.")
                if st.button("🤖 Phân tích lại", key=f"retry_{row['id']}"):
                    status = process_report_ai(row["id"])
                    if status == "Lỗi AI":
                        st.error("Phân tích lại vẫn lỗi, xem chi tiết ở khung trên sau khi tải lại.")
                    else:
                        st.success("Đã phân tích lại.")
                    st.rerun()

    admin_feedback_section()
    _roles_section()
    _accounts_section()
    _audit_log_section()

    st.markdown("### 📊 Thống kê")
    total = len(sb_select("reports", {"select": "id"}))
    st.write(f"Tổng số bản ghi: **{total}**")

    st.markdown("### ⚠️ Reset database")
    st.caption("Thao tác này xóa toàn bộ báo cáo, ảnh và điểm thưởng, không thể khôi phục.")
    typed = st.text_input("Gõ chữ RESET để xác nhận", key="reset_confirm_text")
    if st.button("🗑️ RESET TOÀN BỘ DATABASE", disabled=typed.strip() != "RESET"):
        rows = sb_select("reports", {"select": "id,image_path,cleanup_image_path"})
        for row in rows:
            for path in (row.get("image_path"), row.get("cleanup_image_path")):
                if path:
                    try:
                        storage_delete(path)
                    except Exception:
                        pass
        for row in rows:
            sb_delete("reports", {"id": row["id"]})
        for table in ("user_points", "team_points"):
            try:
                for row in sb_select(table, {"select": "name"}):
                    sb_delete(table, {"name": row["name"]})
            except Exception:
                pass
        log_action("RESET database", "", f"{len(rows)} báo cáo")
        st.session_state.pop("reset_confirm_text", None)
        st.success("Đã reset database và Storage.")
        st.rerun()
