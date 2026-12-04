"""Trang đăng nhập / đăng ký (chỉ cần tên đăng nhập và mật khẩu)."""
import streamlit as st

from ..accounts import PASSWORD_MIN, login_user, register_user


def page_auth():
    st.markdown(
        '<div class="auth-hero">'
        '<div class="auth-hero-icon">🌍</div>'
        '<div class="auth-hero-title">Chào mừng đến Urban GreenEye</div>'
        '<div class="auth-hero-sub">Cùng nhau giữ thành phố sạch đẹp. Đăng nhập để gửi báo cáo, tích điểm và lên bảng xếp hạng.</div>'
        '<div class="feature-row">'
        '<div class="feature"><span>📷</span>Gửi báo cáo</div>'
        '<div class="feature"><span>⭐</span>Tích điểm</div>'
        '<div class="feature"><span>🏆</span>Xếp hạng</div>'
        '</div></div>',
        unsafe_allow_html=True,
    )

    tab_login, tab_register = st.tabs(["🔑 Đăng nhập", "📝 Đăng ký"])

    with tab_login:
        with st.form("login_form"):
            username = st.text_input("Tên đăng nhập", key="login_user")
            password = st.text_input("Mật khẩu", type="password", key="login_pass")
            go = st.form_submit_button("Đăng nhập", type="primary", use_container_width=True)
        if go:
            ok, message = login_user(username, password)
            if ok:
                st.rerun()
            st.error(message)
        st.caption("Quên mật khẩu? Vì không dùng email nên bạn hãy liên hệ quản trị viên để được đặt lại.")

    with tab_register:
        st.caption("Chỉ cần tên đăng nhập và mật khẩu, không cần email hay số điện thoại.")
        with st.form("register_form"):
            username = st.text_input(
                "Tên đăng nhập mới", key="reg_user", placeholder="Ví dụ: minh_anh2026",
                help="3 đến 20 ký tự: chữ không dấu, số, dấu _ hoặc dấu chấm.",
            )
            password = st.text_input("Mật khẩu", type="password", key="reg_pass",
                                     help=f"Ít nhất {PASSWORD_MIN} ký tự.")
            confirm = st.text_input("Nhập lại mật khẩu", type="password", key="reg_confirm")
            go = st.form_submit_button("Tạo tài khoản", type="primary", use_container_width=True)
        if go:
            ok, message = register_user(username, password, confirm)
            if ok:
                st.rerun()
            st.error(message)
        st.caption("Hãy ghi nhớ mật khẩu. Mỗi người nên dùng một tài khoản để điểm được tính đúng.")
