"""Tài khoản người dùng: đăng ký / đăng nhập chỉ bằng tên đăng nhập + mật khẩu, phân quyền theo vai trò,
và giữ đăng nhập khi tải lại trang (cookie chứa mã ngẫu nhiên, trong CSDL chỉ lưu bản băm).

Mật khẩu được băm bằng PBKDF2-SHA256 với salt ngẫu nhiên, không lưu mật khẩu gốc.
"""
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import uuid

import streamlit as st
from streamlit.components.v1 import html as components_html

from .config import get_setting
from .db import sb_delete, sb_insert, sb_select, sb_update
from .security import (
    clear_fails, client_id, lockout_remaining, log_action, rate_limited, register_fail,
)
from .utils import parse_iso_datetime

PBKDF2_ITERATIONS = 200_000
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,20}$")
PASSWORD_MIN, PASSWORD_MAX = 6, 64
REGISTER_LIMIT_PER_HOUR = 3

COOKIE_NAME = "ge_session"
REMEMBER_DAYS = 30

# Vai trò theo thứ tự quyền tăng dần
ROLE_ORDER = {"user": 0, "cleaner": 1, "staff": 2, "admin": 3}
ROLE_LABELS = {
    "user": "Người dân", "cleaner": "Đội dọn dẹp",
    "staff": "Nhân viên kiểm duyệt", "admin": "Quản trị viên",
}
ROLE_ICONS = {"user": "👤", "cleaner": "🧹", "staff": "🛡️", "admin": "👑"}
ADMIN_CODE_MIN_LENGTH = 8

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


# ---------------- Dữ liệu tài khoản ----------------

def _table_missing(exc) -> bool:
    text = str(exc)
    return "app_users" in text and any(k in text for k in ("404", "PGRST", "does not exist"))


def get_user(username: str):
    rows = sb_select("app_users", {"select": "*", "username": f"eq.{username.strip().lower()}", "limit": "1"})
    return rows[0] if rows else None


@st.cache_data(ttl=20, show_spinner=False)
def _fetch_state(user_id):
    """Vai trò và trạng thái hoạt động hiện tại của tài khoản (cache 20 giây).
    Nếu chưa có cột role thì ai cũng là 'user' (không ai có thêm quyền)."""
    rows = None
    for cols in ("id,role,is_active", "id,is_active"):
        try:
            rows = sb_select("app_users", {"select": cols, "id": f"eq.{user_id}", "limit": "1"})
            break
        except Exception:
            rows = None
    if rows is None:  # lỗi kết nối: giữ đăng nhập nhưng không cấp thêm quyền
        return {"exists": True, "active": True, "role": "user"}
    if not rows:
        return {"exists": False, "active": False, "role": "user"}
    row = rows[0]
    role = row.get("role") if row.get("role") in ROLE_ORDER else "user"
    return {"exists": True, "active": row.get("is_active") is not False, "role": role}


def _start_session(row):
    st.session_state.pop("_logged_out", None)
    st.session_state["user"] = {
        "id": row["id"],
        "username": row["username"],
        "display_name": row.get("display_name") or row["username"],
        "role": row.get("role") if row.get("role") in ROLE_ORDER else "user",
    }
    st.session_state["actor"] = f"{row.get('display_name') or row['username']} (@{row['username']})"


def current_user():
    """Người đang đăng nhập (kèm vai trò mới nhất) hoặc None. Tài khoản bị khóa/xóa sẽ bị đăng xuất."""
    user = st.session_state.get("user")
    if not user:
        return None
    state = _fetch_state(user["id"])
    if not state["exists"] or not state["active"]:
        logout()
        return None
    user["role"] = state["role"]
    return user


def has_role(minimum: str) -> bool:
    user = current_user()
    return bool(user) and ROLE_ORDER.get(user.get("role", "user"), 0) >= ROLE_ORDER[minimum]


def role_gate(minimum: str, area: str) -> bool:
    """True nếu tài khoản đủ quyền; ngược lại hiện thông báo và trả False."""
    if has_role(minimum):
        return True
    user = current_user() or {}
    st.warning(
        f"🔒 Khu vực {area} chỉ dành cho **{ROLE_LABELS[minimum]}** trở lên. "
        f"Tài khoản của bạn hiện là **{ROLE_LABELS.get(user.get('role', 'user'))}**. "
        "Hãy liên hệ quản trị viên để được cấp quyền."
    )
    return False


# ---------------- Giữ đăng nhập khi tải lại trang ----------------

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_persistent_session(user_id):
    """Tạo mã đăng nhập ngẫu nhiên: bản băm lưu trong CSDL, bản gốc đặt vào cookie của trình duyệt."""
    token = secrets.token_urlsafe(32)
    expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=REMEMBER_DAYS)
    try:
        sb_insert("login_sessions", {
            "user_id": user_id,
            "token_hash": _token_hash(token),
            "expires_at": expires.isoformat(timespec="seconds"),
        }, return_rows=False)
    except Exception:
        return  # chưa có bảng login_sessions: vẫn đăng nhập bình thường, chỉ không nhớ được khi tải lại
    st.session_state["_session_token"] = token
    st.session_state["_cookie_op"] = ("set", token)


def revoke_all_sessions(user_id):
    try:
        sb_delete("login_sessions", {"user_id": user_id})
    except Exception:
        pass


def apply_pending_cookie():
    """Gọi đầu mỗi lần chạy: nếu có việc ghi/xóa cookie thì chạy một đoạn JS nhỏ trong trình duyệt."""
    op = st.session_state.pop("_cookie_op", None)
    if not op:
        return
    kind, token = op
    if kind == "set":
        cookie = f"{COOKIE_NAME}={token}; max-age={REMEMBER_DAYS * 86400}; path=/; SameSite=Lax; Secure"
    else:
        cookie = f"{COOKIE_NAME}=; max-age=0; path=/; SameSite=Lax; Secure"
    components_html(
        f"<script>try{{window.parent.document.cookie={json.dumps(cookie)};}}catch(e){{}}</script>",
        height=0,
    )


def restore_login_from_cookie():
    """Tự đăng nhập lại từ cookie (chỉ thử một lần mỗi phiên). Trả về user hoặc None."""
    if st.session_state.get("user") or st.session_state.get("_logged_out") or st.session_state.get("_restore_tried"):
        return None
    st.session_state["_restore_tried"] = True
    try:
        token = st.context.cookies.get(COOKIE_NAME)
    except Exception:
        return None
    if not token or not re.fullmatch(r"[A-Za-z0-9_\-]{30,64}", token):
        return None
    try:
        sessions = sb_select("login_sessions", {
            "select": "user_id,expires_at", "token_hash": f"eq.{_token_hash(token)}", "limit": "1"})
        if not sessions:
            return None
        expires = parse_iso_datetime(sessions[0].get("expires_at"))
        if not expires or expires < datetime.datetime.now(datetime.timezone.utc):
            sb_delete("login_sessions", {"token_hash": _token_hash(token)})
            return None
        users = sb_select("app_users", {"select": "*", "id": f"eq.{sessions[0]['user_id']}", "limit": "1"})
    except Exception:
        return None
    if not users or users[0].get("is_active") is False:
        return None
    _start_session(users[0])
    st.session_state["_session_token"] = token
    return current_user()


def logout():
    token = st.session_state.get("_session_token")
    if token:
        try:
            sb_delete("login_sessions", {"token_hash": _token_hash(token)})
        except Exception:
            pass
    st.session_state["_cookie_op"] = ("clear", None)
    for key in ("user", "_session_token", "actor", "nav_page", "current_menu", "chat_messages"):
        st.session_state.pop(key, None)
    st.session_state["_logged_out"] = True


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
    create_persistent_session(row["id"])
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
    create_persistent_session(row["id"])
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
    # Đăng xuất mọi thiết bị khác, giữ thiết bị hiện tại
    revoke_all_sessions(row["id"])
    create_persistent_session(row["id"])
    log_action("đổi mật khẩu", user["username"])
    return True, "Đã đổi mật khẩu. Các thiết bị khác đã bị đăng xuất."


# ---------------- Phân quyền & quản trị ----------------

def claim_admin(user: dict, code: str):
    """Kích hoạt quyền quản trị bằng mã bí mật ADMIN_PIN trong Secrets (dùng cho chủ hệ thống, lần đầu hoặc khi khôi phục)."""
    expected = get_setting("ADMIN_PIN").strip()
    if not expected:
        return False, "Chưa đặt ADMIN_PIN trong Streamlit Secrets nên chưa thể kích hoạt."
    if len(expected) < ADMIN_CODE_MIN_LENGTH:
        return False, f"ADMIN_PIN trong Secrets quá ngắn. Hãy đặt mã dài ít nhất {ADMIN_CODE_MIN_LENGTH} ký tự."
    key = f"claim|{client_id()}"
    wait = lockout_remaining(key)
    if wait:
        return False, f"🔒 Nhập sai quá nhiều lần. Thử lại sau {wait // 60 + 1} phút."
    if not hmac.compare_digest((code or "").encode(), expected.encode()):
        register_fail(key, max_fails=5, lock_seconds=600)
        log_action("kích hoạt quản trị: sai mã", user["username"])
        return False, "Mã không đúng."
    clear_fails(key)
    try:
        sb_update("app_users", {"id": user["id"]}, {"role": "admin"})
    except Exception as exc:
        return False, f"Không cập nhật được vai trò (đã chạy upgrade_schema.sql chưa?): {exc}"
    _fetch_state.clear()
    log_action("kích hoạt quản trị", user["username"])
    return True, "Đã kích hoạt quyền quản trị cho tài khoản của bạn."


def admin_set_role(target_username: str, role: str):
    if role not in ROLE_ORDER:
        return False, "Vai trò không hợp lệ."
    row = get_user(target_username)
    if not row:
        return False, "Không tìm thấy tài khoản."
    if row.get("role") == "admin" and role != "admin":
        admins = sb_select("app_users", {"select": "id", "role": "eq.admin"})
        if len(admins) <= 1:
            return False, "Không thể hạ quyền quản trị viên cuối cùng."
    sb_update("app_users", {"id": row["id"]}, {"role": role})
    _fetch_state.clear()
    log_action("đổi vai trò", row["username"], role)
    return True, f"Đã đặt vai trò {ROLE_LABELS[role]} cho {row['username']}."


def list_staff():
    return sb_select("app_users", {
        "select": "username,display_name,role", "role": "in.(cleaner,staff,admin)",
        "order": "role.desc,username.asc", "limit": "100"})


def admin_reset_password(username: str, new_password: str):
    error = validate_password(new_password, username)
    if error:
        return False, error
    row = get_user(username)
    if not row:
        return False, "Không tìm thấy tài khoản."
    sb_update("app_users", {"id": row["id"]}, {"pw_hash": hash_password(new_password)})
    revoke_all_sessions(row["id"])
    log_action("đặt lại mật khẩu", row["username"])
    return True, f"Đã đặt lại mật khẩu cho {row['username']}."


def admin_set_active(username: str, active: bool):
    row = get_user(username)
    if not row:
        return False, "Không tìm thấy tài khoản."
    sb_update("app_users", {"id": row["id"]}, {"is_active": bool(active)})
    if not active:
        revoke_all_sessions(row["id"])
    _fetch_state.clear()
    log_action("mở khóa tài khoản" if active else "khóa tài khoản", row["username"])
    return True, ("Đã mở khóa " if active else "Đã khóa ") + row["username"]
