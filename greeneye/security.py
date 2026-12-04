"""Giới hạn tần suất, khóa tạm khi thử sai nhiều lần, nhật ký thao tác."""
import threading
import time
import uuid

import streamlit as st

from .db import sb_insert


@st.cache_resource
def _fail_state():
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


def lockout_remaining(key):
    """Số giây còn bị khóa của khóa này (0 nếu không bị khóa)."""
    state = _fail_state()
    with state["lock"]:
        _, until = state["fails"].get(key, (0, 0))
    return max(0, int(until - time.time()))


def register_fail(key, max_fails=5, lock_seconds=300):
    state, now = _fail_state(), time.time()
    with state["lock"]:
        fails, _ = state["fails"].get(key, (0, 0))
        fails += 1
        state["fails"][key] = (0, now + lock_seconds) if fails >= max_fails else (fails, 0)
    return fails


def clear_fails(key):
    state = _fail_state()
    with state["lock"]:
        state["fails"].pop(key, None)
