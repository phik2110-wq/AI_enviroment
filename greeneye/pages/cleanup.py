"""Trang đội dọn dẹp: nhận nhiệm vụ, báo cáo sau dọn."""
import datetime
import json
import uuid

import streamlit as st

from ..db import sb_update, sb_update_safe, show_stored_image, storage_delete, storage_upload
from ..images import prepare_image
from ..maps import show_task_map
from ..reports import (
    add_team_points, get_reports, mark_ai_feedback, maps_link, notify_telegram,
    sla_warning, task_sort_key,
)
from ..accounts import current_user, role_gate
from ..security import log_action
from ..utils import format_vn_time, report_title


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def page_cleanup_team():
    st.subheader("🧹 Đội dọn dẹp nhận nhiệm vụ")
    if not role_gate("cleaner", "đội dọn dẹp"):
        return

    team_name = st.text_input("Tên đội / thành viên", value=(current_user() or {}).get("display_name", ""),
                              placeholder="Ví dụ: Đội Môi Trường A3", key="cleanup_team_name")

    approved = sorted(get_reports("Đã duyệt"), key=task_sort_key)
    st.markdown("## 📌 Nhiệm vụ chờ nhận")
    st.caption(f"{len(approved)} nhiệm vụ đang chờ đội dọn dẹp nhận (xếp theo mức khẩn cấp).")

    if approved:
        for row in approved:
            code = report_title(row)
            with st.container(border=True):
                st.markdown(
                    f"<div class='cleanup-report-head'><span>📋 BÁO CÁO #{code}</span>"
                    f"<span class='cleanup-status-pill'>CHỜ NHẬN</span></div>",
                    unsafe_allow_html=True,
                )
                cols = st.columns([0.95, 1.05])
                with cols[0]:
                    st.markdown(f"**🕒 Gửi lúc**  \n{format_vn_time(row.get('created_at'))}")
                    st.markdown(f"**📍 Địa điểm**  \n{row.get('location') or 'Chưa có địa chỉ'}")
                    st.markdown(f"**📝 Nội dung**  \n{row.get('description') or 'Không có mô tả'}")
                    if row.get("ai_raw_json"):
                        try:
                            ai = json.loads(row["ai_raw_json"])
                            st.markdown(f"🗑️ **Loại rác:** {ai.get('waste_type', '') or 'Chưa xác định'}")
                            st.markdown(f"⚠️ **Mức độ:** {ai.get('severity', '') or 'Chưa xác định'}")
                            if ai.get("urgency"):
                                st.markdown(f"🚨 **Khẩn cấp:** {ai['urgency']}")
                            st.markdown(f"🚚 **Phương án:** {ai.get('dispatch_plan', '') or 'AI chưa đề xuất'}")
                        except Exception:
                            pass
                    if maps_link(row):
                        st.link_button("🧭 Chỉ đường (Google Maps)", maps_link(row), use_container_width=True)
                    if st.button("📌 Nhận nhiệm vụ", key=f"assign_{row['id']}", use_container_width=True):
                        if not team_name.strip():
                            st.error("Nhập tên đội trước.")
                        else:
                            changed = sb_update_safe(
                                "reports", {"id": row["id"], "status": "Đã duyệt"},
                                {"assigned_team": team_name.strip(), "status": "Đang dọn", "claimed_at": _now_iso()},
                                optional_keys=("claimed_at",),
                            )
                            if changed:
                                log_action("nhận nhiệm vụ", row["id"], team_name.strip())
                                st.success(f"Đã nhận nhiệm vụ #{code}.")
                            st.rerun()
                    if st.button("🚫 Không phải rác (AI nhận nhầm)", key=f"notwaste_{row['id']}", use_container_width=True):
                        sb_update("reports", {"id": row["id"]}, {"status": "Spam/Từ chối"})
                        mark_ai_feedback(row["id"], False)
                        log_action("loại báo cáo (không phải rác)", row["id"])
                        st.rerun()
                with cols[1]:
                    if not show_stored_image(row.get("image_path"), "Ảnh hiện trường"):
                        st.caption("Không tải được ảnh hiện trường.")
                st.markdown("#### 📍 Vị trí trên bản đồ")
                show_task_map(row)
    else:
        st.info("Hiện chưa có nhiệm vụ mới đang chờ nhận.")

    active = sorted(get_reports("Đang dọn"), key=task_sort_key)
    st.markdown("## 🧹 Báo cáo sau dọn dẹp")
    st.caption("Mỗi báo cáo được đặt trong một khung riêng để không bị rối khi có nhiều nhiệm vụ.")

    if not active:
        st.info("Chưa có nhiệm vụ đang dọn. Hãy bấm 'Nhận nhiệm vụ' ở phía trên.")
        return

    st.success(f"Bạn đang có {len(active)} nhiệm vụ cần hoàn thành.")
    for row in active:
        code = report_title(row)
        with st.container(border=True):
            st.markdown(
                f"<div class='cleanup-report-head'><span>🧹 BÁO CÁO #{code}</span>"
                f"<span class='cleanup-status-pill active'>ĐANG DỌN</span></div>",
                unsafe_allow_html=True,
            )
            st.caption(
                f"🕒 Gửi lúc {format_vn_time(row.get('created_at'))}  •  "
                f"👷 Đội phụ trách: {row.get('assigned_team') or 'Chưa xác định'}  •  "
                f"📍 {row.get('location') or 'Chưa có vị trí'}"
            )
            warning = sla_warning(row)
            if warning:
                st.warning(warning)
            if maps_link(row):
                st.link_button("🧭 Chỉ đường (Google Maps)", maps_link(row), use_container_width=True)

            cols = st.columns(2)
            with cols[0]:
                st.markdown("**📷 Ảnh hiện trường**")
                show_stored_image(row.get("image_path"), "Ảnh trước khi dọn")
            with cols[1]:
                st.markdown("**📤 Ảnh sau khi dọn**")
                cleanup_photo = st.file_uploader(
                    "Tải ảnh hiện trường sau khi dọn", type=["jpg", "jpeg", "png", "webp"],
                    key=f"cleanup_photo_{row['id']}",
                )
                cleanup_note = st.text_area(
                    "📝 Ghi chú hoàn thành",
                    placeholder="Ví dụ: Đã thu gom toàn bộ rác và vệ sinh khu vực.",
                    key=f"cleanup_note_{row['id']}",
                )
                if st.button("✅ Xác nhận đã dọn xong", key=f"finish_{row['id']}", type="primary", use_container_width=True):
                    if not cleanup_photo:
                        st.error("Cần tải ảnh sau khi dọn.")
                    else:
                        try:
                            prepared = prepare_image(cleanup_photo.getvalue())
                            cleanup_path = f"cleanup/{row['id']}_{uuid.uuid4().hex}.jpg"
                            storage_upload(prepared, cleanup_path)
                            updated = sb_update("reports", {"id": row["id"]}, {
                                "status": "Đã dọn",
                                "cleanup_image_path": cleanup_path,
                                "cleanup_note": cleanup_note.strip(),
                                "cleaned_at": _now_iso(),
                            })
                            if not updated:
                                storage_delete(cleanup_path)
                                raise RuntimeError("Không cập nhật được trạng thái báo cáo trên Supabase.")
                            try:
                                add_team_points(row.get("assigned_team") or team_name, 10)
                            except Exception:
                                pass  # bảng xếp hạng được suy ra từ reports
                            log_action("hoàn thành dọn", row["id"], row.get("assigned_team") or "")
                            notify_telegram(f"✅ Đã dọn xong #{code} bởi {row.get('assigned_team') or 'đội dọn dẹp'}.")
                            st.success(f"Đã hoàn thành báo cáo #{code}.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Lỗi: {exc}")
            st.markdown("#### 📍 Vị trí nhiệm vụ")
            show_task_map(row)
