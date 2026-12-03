"""Tài khoản người dùng: đăng ký / đăng nhập chỉ bằng tên đăng nhập + mật khẩu (không cần email, số điện thoại).

Mật khẩu được băm bằng PBKDF2-SHA256 với salt ngẫu nhiên, không lưu mật khẩu gốc.
"""
import datetime
import hashlib
import hmac
import os
import re
import time
import uuid

import streamlit as st

from .db import sb_insert, sb_select, sb_update
from .security import (
    clear_fails, client_id, lockout_remaining, log_action, rate_limited, register_fail,
)

PBKDF2_ITERATIONS = 200_000
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,20}$")
PASSWORD_MIN, PASSWORD_MAX = 6, 64
SESSION_TTL_SECONDS = 12 * 3600
REGISTER_LIMIT_PER_HOUR = 3

_COMMON_PASSWORDS = {
    "123456", "1234567", "12345678", "123456789", "111111", "000000", "password",
    "matkhau", "qwerty", "abc123", "654321", "112233", "123123",
}

USERS_SQL_HINT = (
    "Chưa có bảng `app_users` trên Supabase. Hãy mở **SQL Editor** và chạy file "
    "`upgrade_schema.sql` đi kèm app, rồi thử lại."
)


# ---------------- Mật khẩu ----------------

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt_hex, hash_hex = str(stored).split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), hash_hex)
    except Exception:
        return False


_DUMMY_HASH = hash_password("mat-khau-gia-de-can-bang-thoi-gian")


def validate_username(username: str) -> str:
    if not USERNAME_RE.fullmatch(username or ""):
        return "Tên đăng nhập gồm 3 đến 20 ký tự: chữ không dấu, số, dấu _ hoặc dấu chấm (không có khoảng trắng)."
    return ""


def validate_password(password: str, username: str = "") -> str:
    if len(password or "") < PASSWORD_MIN:
        return f"Mật khẩu cần ít nhất {PASSWORD_MIN} ký tự."
    if len(password) > PASSWORD_MAX:
        return f"Mật khẩu tối đa {PASSWORD_MAX} ký tự."
    if password.lower() in _COMMON_PASSWORDS or (username and password.lower() == username.lower()):
        return "Mật khẩu quá dễ đoán, hãy chọn mật khẩu khác."
    return ""


# ---------------- Dữ liệu ----------------

def _table_missing(exc) -> bool:
    text = str(exc)
    return "app_users" in text and any(k in text for k in ("404", "PGRST", "does not exist"))


def get_user(username: str):
    rows = sb_select("app_users", {"select": "*", "username": f"eq.{username.strip().lower()}", "limit": "1"})
    return rows[0] if rows else None


def _start_session(row):
    st.session_state["user"] = {
        "id": row["id"],
        "username": row["username"],
        "display_name": row.get("display_name") or row["username"],
    }
    st.session_state["user_login_ts"] = time.time()


def current_user():
    user = st.session_state.get("user")
    if not user:
        return None
    if time.time() - st.session_state.get("user_login_ts", 0) > SESSION_TTL_SECONDS:
        logout()
        return None
    return user


def logout():
    for key in ("user", "user_login_ts", "nav_page", "current_menu", "chat_messages"):
        st.session_state.pop(key, None)


# ---------------- Đăng ký / đăng nhập ----------------

def register_user(username: str, password: str, confirm: str):
    """Trả (ok, thông_báo). Thành công thì tự đăng nhập."""
    username = (username or "").strip()
    error = validate_username(username) or validate_password(password, username)
    if error:
        return False, error
    if password != confirm:
        return False, "Mật khẩu nhập lại không khớp."

    blocked, wait = rate_limited(f"register|{client_id()}", REGISTER_LIMIT_PER_HOUR, 3600)
    if blocked:
        return False, f"Bạn đã tạo quá nhiều tài khoản. Thử lại sau {wait // 60 + 1} phút."

    key = username.lower()
    try:
        if get_user(key):
            return False, "Tên đăng nhập này đã có người dùng, hãy chọn tên khác."
        row = {
            "id": str(uuid.uuid4()),
            "username": key,
            "display_name": username,
            "pw_hash": hash_password(password),
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        }
        sb_insert("app_users", row, return_rows=False)
    except RuntimeError as exc:
        text = str(exc).lower()
        if "23505" in text or "duplicate" in text:
            return False, "Tên đăng nhập này đã có người dùng, hãy chọn tên khác."
        if _table_missing(exc):
            return False, USERS_SQL_HINT
        return False, f"Không tạo được tài khoản: {exc}"

    _start_session(row)
    log_action("đăng ký tài khoản", key)
    return True, "Tạo tài khoản thành công."


def login_user(username: str, password: str):
    """Trả (ok, thông_báo)."""
    username = (username or "").strip()
    key = username.lower()
    if not key or not password:
        return False, "Vui lòng nhập tên đăng nhập và mật khẩu."

    per_client = f"login|{client_id()}|{key}"
    per_user = f"login-user|{key}"
    wait = max(lockout_remaining(per_client), lockout_remaining(per_user))
    if wait:
        return False, f"🔒 Đăng nhập sai quá nhiều lần. Thử lại sau {wait // 60 + 1} phút."

    try:
        row = get_user(key)
    except RuntimeError as exc:
        return False, USERS_SQL_HINT if _table_missing(exc) else f"Không đăng nhập được: {exc}"

    ok = verify_password(password, row["pw_hash"] if row else _DUMMY_HASH)
    if not (row and ok):
        register_fail(per_client, max_fails=5, lock_seconds=300)
        register_fail(per_user, max_fails=20, lock_seconds=600)
        return False, "Sai tên đăng nhập hoặc mật khẩu."
    if row.get("is_active") is False:
        return False, "Tài khoản này đã bị khóa. Vui lòng liên hệ quản trị viên."

    clear_fails(per_client)
    try:
        sb_update("app_users", {"id": row["id"]},
                  {"last_login_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")})
    except Exception:
        pass
    _start_session(row)
    return True, "Đăng nhập thành công."


def change_password(user: dict, old: str, new: str, confirm: str):
    error = validate_password(new, user["username"])
    if error:
        return False, error
    if new != confirm:
        return False, "Mật khẩu mới nhập lại không khớp."
    row = get_user(user["username"])
    if not row or not verify_password(old, row["pw_hash"]):
        return False, "Mật khẩu hiện tại không đúng."
    sb_update("app_users", {"id": row["id"]}, {"pw_hash": hash_password(new)})
    log_action("đổi mật khẩu", user["username"])
    return True, "Đã đổi mật khẩu."


# ---------------- Quản trị ----------------

def admin_reset_password(username: str, new_password: str):
    error = validate_password(new_password, username)
    if error:
        return False, error
    row = get_user(username)
    if not row:
        return False, "Không tìm thấy tài khoản."
    sb_update("app_users", {"id": row["id"]}, {"pw_hash": hash_password(new_password)})
    log_action("đặt lại mật khẩu", row["username"])
    return True, f"Đã đặt lại mật khẩu cho {row['username']}."


def admin_set_active(username: str, active: bool):
    row = get_user(username)
    if not row:
        return False, "Không tìm thấy tài khoản."
    sb_update("app_users", {"id": row["id"]}, {"is_active": bool(active)})
    log_action("mở khóa tài khoản" if active else "khóa tài khoản", row["username"])
    return True, ("Đã mở khóa " if active else "Đã khóa ") + row["username"]
