"""Phản ánh & báo lỗi trang web (người dân gửi, quản trị xem)."""
import datetime
import time
import uuid
from html import escape

import streamlit as st

from ..accounts import current_user
from ..config import MAX_IMAGE_MB
from ..db import sb_delete, sb_insert, sb_select, sb_update, show_stored_image, storage_delete, storage_upload
from ..images import prepare_image
from ..nav import (
    MENU_ADMIN, MENU_CHAT, MENU_CLEANUP, MENU_COMPLETED, MENU_FEEDBACK, MENU_HOTSPOTS,
    MENU_LEADERBOARD, MENU_PROFILE, MENU_REPORT, MENU_SPAM, MENU_STATS, MENU_TRACK,
)
from ..security import log_action
from ..utils import format_vn_time

FEEDBACK_CATEGORIES = ["🐞 Báo lỗi trang web", "💡 Góp ý cải thiện", "📢 Phản ánh khác"]
FEEDBACK_MIN_MESSAGE = 10
FEEDBACK_MAX_MESSAGE = 1500
FEEDBACK_MIN_INTERVAL_SECONDS = 30
FEEDBACK_RLS_HINT = (
    "Bảng `feedbacks` đang chặn ghi dữ liệu (RLS). Quản trị viên hãy mở Supabase > SQL Editor "
    "và chạy lại file `feedbacks_schema.sql` bản mới (có phần tạo policy), rồi thử lại."
)
FEEDBACK_SQL_HINT = (
    "Chưa có bảng `feedbacks` trên Supabase. Hãy mở **SQL Editor** và chạy file "
    "`feedbacks_schema.sql` đi kèm app, rồi thử lại."
)


def insert_feedback(sender_name, contact, category, page_name, message, image_path):
    row = {
        "id": str(uuid.uuid4()),
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "sender_name": sender_name,
        "contact": contact,
        "category": category,
        "page_name": page_name,
        "message": message,
        "image_path": image_path,
        "status": "Mới",
    }
    sb_insert("feedbacks", row, return_rows=False)
    return row["id"]


def page_feedback():
    st.subheader("📝 Phản ánh & báo lỗi trang web")
    st.caption(
        "Bạn gặp lỗi khi dùng trang web hoặc có góp ý để ứng dụng tốt hơn? "
        "Hãy gửi cho chúng mình. Các mục có dấu * là bắt buộc."
    )

    with st.container(border=True):
        _me = current_user() or {}
        name = st.text_input("Tên của bạn *", value=_me.get("display_name", ""),
                             placeholder="Nhập tên hoặc biệt danh", key="fb_name")
        category = st.selectbox("Loại phản ánh *", FEEDBACK_CATEGORIES, key="fb_category")
        page_options = ["Không rõ / toàn trang"] + [
            MENU_REPORT, MENU_TRACK, MENU_PROFILE, MENU_CHAT, MENU_FEEDBACK, MENU_CLEANUP, MENU_COMPLETED,
            MENU_HOTSPOTS, MENU_LEADERBOARD, MENU_STATS, MENU_SPAM, MENU_ADMIN,
        ]
        page_name = st.selectbox("Lỗi xảy ra ở mục nào?", page_options, key="fb_page")
        message = st.text_area(
            "Nội dung *",
            placeholder="Mô tả bạn đã làm gì, điều gì xảy ra và bạn mong muốn điều gì...",
            height=150, max_chars=FEEDBACK_MAX_MESSAGE, key="fb_message",
        )
        contact = st.text_input(
            "Số điện thoại / email (không bắt buộc)",
            placeholder="Để chúng mình liên hệ lại nếu cần", key="fb_contact",
        )
        shot = st.file_uploader(
            "Ảnh chụp màn hình (không bắt buộc)", type=["jpg", "jpeg", "png", "webp"],
            key="fb_shot", help=f"Tối đa {MAX_IMAGE_MB} MB.",
        )
        submit = st.button("📨 Gửi phản ánh", type="primary", use_container_width=True, key="fb_submit")

    if not submit:
        return

    missing = []
    if not name.strip():
        missing.append("Tên của bạn")
    if len(message.strip()) < FEEDBACK_MIN_MESSAGE:
        missing.append(f"Nội dung (ít nhất {FEEDBACK_MIN_MESSAGE} ký tự)")
    if missing:
        st.error("⚠️ Vui lòng điền đủ thông tin trước khi gửi. Còn thiếu:\n\n" + "\n".join(f"- {m}" for m in missing))
        return

    wait = FEEDBACK_MIN_INTERVAL_SECONDS - (time.time() - st.session_state.get("fb_last_ts", 0))
    if wait > 0:
        st.warning(f"Bạn vừa gửi phản ánh. Vui lòng chờ khoảng {int(wait) + 1} giây rồi gửi tiếp.")
        return

    image_path = None
    try:
        if shot:
            prepared = prepare_image(shot.getvalue())
            image_path = f"feedback/{uuid.uuid4().hex}.jpg"
            storage_upload(prepared, image_path)
        try:
            insert_feedback(
                sender_name=name.strip(), contact=contact.strip(), category=category,
                page_name="" if page_name.startswith("Không rõ") else page_name,
                message=message.strip(), image_path=image_path,
            )
        except Exception:
            if image_path:
                try:
                    storage_delete(image_path)
                except Exception:
                    pass
            raise
    except Exception as exc:
        text = str(exc)
        if "42501" in text or "row-level security" in text.lower():
            st.error(FEEDBACK_RLS_HINT)
        elif "feedbacks" in text and ("404" in text or "PGRST" in text or "does not exist" in text):
            st.error(FEEDBACK_SQL_HINT)
        else:
            st.error(f"❌ Chưa gửi được phản ánh: {exc}")
        return

    st.session_state["fb_last_ts"] = time.time()
    st.success("✅ Cảm ơn bạn! Phản ánh đã được gửi tới quản trị viên.")


def admin_feedback_section():
    """Hiển thị trong trang Quản trị: danh sách phản ánh của người dùng."""
    st.markdown("### 📨 Phản ánh & báo lỗi từ người dùng")
    try:
        rows = sb_select("feedbacks", {"select": "*", "order": "created_at.desc", "limit": "100"})
    except Exception as exc:
        if "feedbacks" in str(exc):
            st.warning(FEEDBACK_SQL_HINT)
        else:
            st.error(f"Không tải được phản ánh: {exc}")
        return

    new_count = sum(1 for r in rows if r.get("status") == "Mới")
    st.caption(f"Tổng {len(rows)} phản ánh gần nhất • {new_count} phản ánh mới.")

    show_new_only = st.checkbox("Chỉ hiện phản ánh mới", value=True, key="fb_only_new")
    shown = [r for r in rows if r.get("status") == "Mới"] if show_new_only else rows
    if not shown:
        st.success("Không có phản ánh nào cần xử lý.")
        return

    for row in shown:
        with st.container(border=True):
            st.markdown(f"**{escape(str(row.get('category') or ''))}** • {escape(str(row.get('status') or ''))}")
            st.caption(
                f"👤 {row.get('sender_name') or 'Ẩn danh'}"
                f"  •  🕒 {format_vn_time(row.get('created_at'), with_ago=False)}"
                + (f"  •  📍 {row['page_name']}" if row.get("page_name") else "")
            )
            st.write(row.get("message") or "")
            if row.get("contact"):
                st.caption(f"📞 Liên hệ: {row['contact']}")
            if row.get("image_path"):
                show_stored_image(row["image_path"], "Ảnh đính kèm")

            cols = st.columns(2)
            with cols[0]:
                if row.get("status") == "Mới" and st.button(
                    "✅ Đã xử lý", key=f"fb_done_{row['id']}", use_container_width=True
                ):
                    sb_update("feedbacks", {"id": row["id"]}, {"status": "Đã xử lý"})
                    log_action("đã xử lý phản ánh", row["id"])
                    st.rerun()
            with cols[1]:
                if st.button("🗑️ Xóa", key=f"fb_del_{row['id']}", use_container_width=True):
                    if row.get("image_path"):
                        try:
                            storage_delete(row["image_path"])
                        except Exception:
                            pass
                    sb_delete("feedbacks", {"id": row["id"]})
                    log_action("xóa phản ánh", row["id"])
                    st.rerun()
