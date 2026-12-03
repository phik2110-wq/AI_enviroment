"""Urban GreenEye AI: điểm vào của ứng dụng. Logic nằm trong thư mục greeneye/."""
import streamlit as st

# set_page_config phải là lệnh Streamlit đầu tiên.
st.set_page_config(
    page_title="Urban GreenEye AI",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from greeneye import nav  # noqa: E402
from greeneye.accounts import current_user  # noqa: E402
from greeneye.db import cleanup_expired_spam, init_db  # noqa: E402
from greeneye.pages.admin import page_admin  # noqa: E402
from greeneye.pages.auth import page_auth  # noqa: E402
from greeneye.pages.chatbot import page_chatbot  # noqa: E402
from greeneye.pages.cleanup import page_cleanup_team  # noqa: E402
from greeneye.pages.completed import page_completed  # noqa: E402
from greeneye.pages.feedback import page_feedback  # noqa: E402
from greeneye.pages.hotspots import page_hotspots  # noqa: E402
from greeneye.pages.leaderboard import page_leaderboard  # noqa: E402
from greeneye.pages.profile import page_profile  # noqa: E402
from greeneye.pages.report import page_report  # noqa: E402
from greeneye.pages.spam import page_spam  # noqa: E402
from greeneye.pages.stats import page_stats  # noqa: E402
from greeneye.pages.track import page_track  # noqa: E402
from greeneye.reports import kick_pending_sweep  # noqa: E402
from greeneye.security import expire_access, revoke_access  # noqa: E402
from greeneye.ui import inject_css, show_header, show_stats, sidebar_menu  # noqa: E402

ROUTES = {
    nav.MENU_REPORT: page_report,
    nav.MENU_TRACK: page_track,
    nav.MENU_PROFILE: lambda: page_profile(current_user()),
    nav.MENU_CHAT: page_chatbot,
    nav.MENU_FEEDBACK: page_feedback,
    nav.MENU_CLEANUP: page_cleanup_team,
    nav.MENU_COMPLETED: page_completed,
    nav.MENU_HOTSPOTS: page_hotspots,
    nav.MENU_LEADERBOARD: page_leaderboard,
    nav.MENU_STATS: page_stats,
    nav.MENU_SPAM: page_spam,
    nav.MENU_ADMIN: page_admin,
}

inject_css()
init_db()
try:
    cleanup_expired_spam()
except Exception:
    pass

show_header()

# Bắt buộc đăng nhập: chưa đăng nhập chỉ thấy trang đăng nhập/đăng ký.
user = current_user()
if user is None:
    sidebar_menu(user=None)
    page_auth()
    st.stop()

kick_pending_sweep()
show_stats()

expire_access()
page = sidebar_menu(user)

# Đổi mục = thu hồi quyền tạm thời. Phải nhập PIN lại ở mục mới.
_previous_page = st.session_state.get("current_menu")
if _previous_page is None:
    st.session_state["current_menu"] = page
elif _previous_page != page:
    revoke_access()
    st.session_state["current_menu"] = page

ROUTES.get(page, page_report)()
