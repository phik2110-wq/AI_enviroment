"""Trang đội dọn dẹp: nhận nhiệm vụ, báo cáo sau dọn (có AI xác minh ảnh trước/sau)."""
import datetime
import json
import uuid

import streamlit as st

from ..accounts import current_user, role_gate
from ..ai_verify import decide_cleanup, verify_cleanup
from ..db import sb_update, sb_update_safe, show_stored_image, storage_delete, storage_upload
from ..images import hash_distance, image_dhash, prepare_image
from ..maps import show_task_map
from ..photo_checks import cleanup_photo_flags, read_exif_info
from ..privacy import anonymize_image
from ..reports import (
    add_team_points, find_duplicate_cleanup_image, get_reports, mark_ai_feedback, maps_link,
    notify_telegram, task_sort_key, wait_label,
)
from ..security import log_action
from ..utils import format_vn_time, report_title

_CLEANUP_COLS = ("cleanup_image_hash", "cleanup_ai_json", "cleanup_check", "cleanup_review_note")


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _flash(kind, message):
    st.session_state["cleanup_flash"] = (kind, message)


def _finish_cleanup(row, code, team_name, photo, note):
    """Kiểm tra ảnh sau dọn rồi lưu. Ảnh ổn thì tự xác nhận, nghi vấn thì chờ nhân viên xác minh."""
    raw = photo.getvalue()
    info = read_exif_info(raw)
    prepared = prepare_image(raw)
    ahash = image_dhash(prepared)

    # Chặn thẳng các kiểu gian lận rõ ràng
    if row.get("image_hash") and hash_distance(ahash, row["image_hash"]) <= 3:
        st.error("Ảnh sau dọn giống hệt ảnh trước khi dọn. Hãy chụp lại khu vực sau khi đã dọn xong.")
        return
    dup = find_duplicate_cleanup_image(ahash)
    if dup and dup.get("id") != row["id"]:
        st.error(f"Ảnh này đã được dùng cho nhiệm vụ #{dup.get('code') or ''} trước đó. Hãy chụp ảnh mới.")
        return

    flags = cleanup_photo_flags(info, row)
    safe, privacy = anonymize_image(prepared)  # làm mờ mặt/biển số (cả người trong đội)
    ai = verify_cleanup(safe, row)
    status, check, reasons = decide_cleanup(ai, flags)

    path = f"cleanup/{row['id']}_{uuid.uuid4().hex}.jpg"
    storage_upload(safe, path)
    payload = {
        "status": status,
        "cleanup_image_path": path,
        "cleanup_note": note.strip(),
        "cleaned_at": _now_iso(),
        "cleanup_image_hash": ahash,
        "cleanup_ai_json": json.dumps({"ai": ai, "flags": flags, "reasons": reasons, "privacy": privacy},
                                      ensure_ascii=False),
        "cleanup_check": check,
        "cleanup_review_note": None,
    }
    updated = sb_update_safe("reports", {"id": row["id"]}, payload, optional_keys=_CLEANUP_COLS)
    if not updated:
        storage_delete(path)
        raise RuntimeError("Không cập nhật được trạng thái báo cáo trên Supabase.")

    team = row.get("assigned_team") or team_name
    if status == "Đã dọn":
        try:
            add_team_points(team, 10)
        except Exception:
            pass  # bảng xếp hạng được suy ra từ reports
        log_action("hoàn thành dọn (AI xác nhận)", row["id"], team or "")
        notify_telegram(f"✅ Đã dọn xong #{code} bởi {team or 'đội dọn dẹp'} (AI xác nhận).")
        _flash("success", f"Đã hoàn thành báo cáo #{code}. AI xác nhận khu vực đã sạch.")
    else:
        log_action("gửi dọn dẹp chờ xác minh", row["id"], "; ".join(reasons))
        notify_telegram(f"🧐 Cần xác minh dọn #{code} ({team or 'đội dọn dẹp'}): " + "; ".join(reasons))
        _flash("info", f"Đã gửi báo cáo #{code}. Nhân viên sẽ xác minh trước khi tính hoàn thành. Lý do: "
                       + "; ".join(reasons))
    st.rerun()


def page_cleanup_team():
    st.subheader("🧹 Đội dọn dẹp nhận nhiệm vụ")
    if not role_gate("cleaner", "đội dọn dẹp"):
        return

    flash = st.session_state.pop("cleanup_flash", None)
    if flash:
        (st.success if flash[0] == "success" else st.info)(flash[1])

    team_name = st.text_input("Tên đội / thành viên", value=(current_user() or {}).get("display_name", ""),
                              placeholder="Ví dụ: Đội Môi Trường A3", key="cleanup_team_name")

    approved = sorted(get_reports("Đã duyệt"), key=task_sort_key)
    st.markdown("## 📌 Nhiệm vụ chờ nhận")
    st.caption(f"{len(approved)} nhiệm vụ đang chờ đội dọn dẹp nhận (xếp theo mức khẩn cấp và khối lượng).")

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
                    st.caption(f"{wait_label(row)} • Nhận sớm, dọn nhanh nhất có thể.")
                    st.markdown(f"**📍 Địa điểm**  \n{row.get('location') or 'Chưa có địa chỉ'}")
                    st.markdown(f"**📝 Nội dung**  \n{row.get('description') or 'Không có mô tả'}")
                    if row.get("ai_raw_json"):
                        try:
                            ai = json.loads(row["ai_raw_json"])
                            st.markdown(f"🗑️ **Loại rác:** {ai.get('waste_type', '') or 'Chưa xác định'}")
                            st.markdown(f"⚠️ **Mức độ:** {ai.get('severity', '') or 'Chưa xác định'}")
                            if ai.get("urgency"):
                                st.markdown(f"🚨 **Khẩn cấp:** {ai['urgency']}")
                            volume = row.get("waste_volume") or ai.get("volume_level")
                            if volume:
                                st.markdown(f"📦 **Khối lượng (AI ước lượng):** {volume}")
                            equipment = row.get("equipment") or ai.get("needed_equipment")
                            if equipment:
                                st.markdown(f"🧰 **Nên mang theo:** {equipment}")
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

    pending = get_reports("Chờ xác minh dọn")
    if pending:
        st.markdown("## 🧐 Đã gửi, chờ nhân viên xác minh")
        st.caption("Các nhiệm vụ này chỉ được tính hoàn thành sau khi nhân viên xác nhận.")
        for row in pending:
            st.caption(f"📋 #{report_title(row)} • 👷 {row.get('assigned_team') or 'Chưa rõ'} • 📍 {row.get('location') or ''}")

    active = sorted(get_reports("Đang dọn"), key=task_sort_key)
    st.markdown("## 🧹 Báo cáo sau dọn dẹp")
    st.caption("Chụp ảnh khu vực SAU khi dọn. AI sẽ so với ảnh ban đầu; ảnh rõ ràng, đúng nơi thì được duyệt ngay.")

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
            if row.get("cleanup_review_note"):
                st.error(f"❌ Nhân viên trả về: {row['cleanup_review_note']}. Hãy dọn lại và chụp ảnh mới.")
            st.info(f"{wait_label(row)} • Hãy dọn nhanh nhất có thể.")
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
                            with st.spinner("AI đang kiểm tra ảnh sau dọn..."):
                                _finish_cleanup(row, code, team_name, cleanup_photo, cleanup_note)
                        except Exception as exc:
                            st.error(f"Lỗi: {exc}")
            st.markdown("#### 📍 Vị trí nhiệm vụ")
            show_task_map(row)
