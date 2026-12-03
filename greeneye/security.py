"""PIN (chỉ đọc từ Secrets), khóa khi nhập sai, giới hạn tần suất, nhật ký thao tác."""
import hmac
import threading
import time
import uuid

import streamlit as st

from .config import get_setting
from .db import sb_insert

PIN_SCOPES = {
    "admin_unlocked": "ADMIN_PIN",
    "team_unlocked": "TEAM_PIN",
    "staff_unlocked": "STAFF_PIN",
}
ACCESS_FLAGS = ("admin_unlocked", "admin_full_access", "team_unlocked", "staff_unlocked")
MAX_PIN_FAILS = 5
PIN_LOCK_SECONDS = 300
ACCESS_TTL_SECONDS = 1800  # tự đăng xuất sau 30 phút


@st.cache_resource
def _pin_state():
    return {"lock": threading.Lock(), "fails": {}}


@st.cache_resource
def _rate_state():
    return {"lock": threading.Lock(), "hits": {}}


def client_id():
    try:
        ip = (st.context.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    except Exception:
        ip = ""
    return ip or st.session_state.setdefault("_sid", uuid.uuid4().hex)


def lockout_remaining(key):
    """Số giây còn bị khóa của khóa này (0 nếu không bị khóa)."""
    state = _pin_state()
    with state["lock"]:
        _, until = state["fails"].get(key, (0, 0))
    return max(0, int(until - time.time()))


def register_fail(key, max_fails=MAX_PIN_FAILS, lock_seconds=PIN_LOCK_SECONDS):
    state, now = _pin_state(), time.time()
    with state["lock"]:
        fails, _ = state["fails"].get(key, (0, 0))
        fails += 1
        state["fails"][key] = (0, now + lock_seconds) if fails >= max_fails else (fails, 0)
    return fails


def clear_fails(key):
    state = _pin_state()
    with state["lock"]:
        state["fails"].pop(key, None)


def log_action(action, target="", detail=""):
    """Ghi nhật ký thao tác; lỗi ghi log không làm hỏng thao tác chính."""
    try:
        sb_insert("audit_logs", {
            "actor": st.session_state.get("actor") or "không rõ",
            "action": action,
            "target": str(target),
            "detail": str(detail)[:500],
        }, return_rows=False)
    except Exception:
        pass


def rate_limited(key, limit, window_seconds):
    """Trả (bị_chặn, số_giây_phải_chờ)."""
    now, state = time.time(), _rate_state()
    with state["lock"]:
        hits = [t for t in state["hits"].get(key, []) if now - t < window_seconds]
        if len(hits) >= limit:
            state["hits"][key] = hits
            return True, int(window_seconds - (now - hits[0]))
        hits.append(now)
        state["hits"][key] = hits
    return False, 0


def _check_pin(pin, scope, expected):
    state, cid, now = _pin_state(), f"{client_id()}|{scope}", time.time()
    with state["lock"]:
        fails, until = state["fails"].get(cid, (0, 0))
        if until > now:
            return False, f"🔒 Nhập sai quá nhiều lần. Thử lại sau {int(until - now) // 60 + 1} phút."

    admin = get_setting("ADMIN_PIN").strip()
    ok_scope = hmac.compare_digest(pin.encode(), expected.encode())
    ok_admin = bool(admin) and hmac.compare_digest(pin.encode(), admin.encode())

    if ok_scope or ok_admin:
        with state["lock"]:
            state["fails"].pop(cid, None)
        st.session_state[scope] = True
        if ok_admin:
            st.session_state["admin_full_access"] = True
        st.session_state["access_exp"] = now + ACCESS_TTL_SECONDS
        log_action("đăng nhập", scope, "toàn quyền" if ok_admin else "")
        return True, ""

    fails += 1
    with state["lock"]:
        state["fails"][cid] = (0, now + PIN_LOCK_SECONDS) if fails >= MAX_PIN_FAILS else (fails, 0)
    log_action("sai PIN", scope)
    if fails >= MAX_PIN_FAILS:
        return False, "🔒 Sai quá 5 lần, khóa 5 phút."
    return False, f"Mã PIN không đúng. Còn {MAX_PIN_FAILS - fails} lần thử."


def pin_gate(scope, label, area):
    """Trả True nếu đã mở khóa; nếu chưa thì vẽ ô nhập PIN và trả False."""
    if st.session_state.get(scope) or st.session_state.get("admin_full_access"):
        return True
    secret_name = PIN_SCOPES[scope]
    expected = get_setting(secret_name).strip()
    if not expected:
        st.error(f"🔒 Khu vực {area} đang khóa vì chưa đặt {secret_name} trong Streamlit Secrets.")
        return False

    user = st.session_state.get("user") or {}
    pin = st.text_input(label, type="password", key=f"{scope}_pin_input")
    if st.button(f"→ Vào khu vực {area}", key=f"{scope}_login", use_container_width=True):
        st.session_state["actor"] = user.get("display_name") or "không rõ"
        ok, msg = _check_pin(pin, scope, expected)
        if ok:
            st.rerun()
        st.error(msg)
    st.info("Nhập mã PIN rồi bấm nút để vào.")
    return False


def expire_access():
    """Hết phiên thì thu hồi mọi quyền."""
    if time.time() > st.session_state.get("access_exp", 0):
        for key in ACCESS_FLAGS:
            st.session_state[key] = False


def revoke_access():
    for key in ACCESS_FLAGS:
        st.session_state[key] = False
    for key in ("admin_unlocked_pin", "access_exp"):
        st.session_state.pop(key, None)
    for scope in PIN_SCOPES:
        st.session_state.pop(f"{scope}_pin_input", None)
