"""Trang chat AI về rác thải."""
import time

import streamlit as st

from ..ai_chat import (
    CHAT_LOCKED_MSG, CHAT_MAX_INPUT, CHAT_MAX_QUESTIONS_PER_SESSION, CHAT_MAX_VIOLATIONS,
    CHAT_MIN_INTERVAL_SECONDS, CHAT_REFUSAL, chat_guard, chat_output_leaks,
    chat_smalltalk_reply, chat_with_cloudflare,
)
from ..ai_vision import cloudflare_configured

CHAT_GREETING = (
    "Xin chào! 👋 Mình là **Trợ lý Mắt Xanh**. Bạn có thể hỏi mình về cách "
    "phân loại và xử lý các loại rác như nhựa, giấy, pin, rác điện tử, rác hữu cơ..."
)
CHAT_SUGGESTIONS = [
    "Pin cũ bỏ ở đâu?",
    "Hộp xốp đựng đồ ăn có tái chế được không?",
    "Cách phân loại rác tại nhà?",
    "Dầu ăn thừa xử lý thế nào?",
]


def _chat_api_history():
    """Chỉ gửi cho AI những tin hợp lệ; tin bị chặn/từ chối không bao giờ được gửi đi."""
    return [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.get("chat_messages", [])
        if not m.get("blocked")
    ]


def page_chatbot():
    st.subheader("💬 Chat với AI về các loại rác")
    st.caption("Hỏi nhanh về cách phân loại, xử lý và tái chế rác thải. Trợ lý chỉ trả lời về chủ đề rác thải.")

    if not cloudflare_configured():
        st.error("🔴 Chưa cấu hình Cloudflare Workers AI nên chưa thể chat.")
        return
    if st.session_state.get("chat_violations", 0) >= CHAT_MAX_VIOLATIONS:
        st.error(CHAT_LOCKED_MSG)
        return
    if "chat_messages" not in st.session_state:
        st.session_state["chat_messages"] = []

    pending = st.session_state.pop("chat_pending", None)

    top_cols = st.columns([4, 1])
    with top_cols[1]:
        if st.button("🧹 Xóa chat", use_container_width=True, key="chat_clear"):
            st.session_state["chat_messages"] = []
            st.rerun()

    if not st.session_state["chat_messages"]:
        st.markdown("**Gợi ý nhanh:**")
        sug_cols = st.columns(2)
        for i, text in enumerate(CHAT_SUGGESTIONS):
            with sug_cols[i % 2]:
                if st.button(text, key=f"chat_sug_{i}", use_container_width=True):
                    st.session_state["chat_pending"] = text
                    st.rerun()

    with st.chat_message("assistant", avatar="🌱"):
        st.markdown(CHAT_GREETING)

    for msg in st.session_state["chat_messages"]:
        with st.chat_message(msg["role"], avatar="🌱" if msg["role"] == "assistant" else "🧑"):
            st.markdown(msg["content"])

    user_text = pending or st.chat_input("Nhập câu hỏi về rác thải...", key="chat_input_box")
    if not user_text:
        return
    user_text = user_text.strip()
    if not user_text:
        return
    if len(user_text) > CHAT_MAX_INPUT:
        st.warning(f"Câu hỏi quá dài (tối đa {CHAT_MAX_INPUT} ký tự). Bạn hãy hỏi ngắn gọn hơn nhé.")
        return

    now = time.time()
    if now - st.session_state.get("chat_last_ts", 0) < CHAT_MIN_INTERVAL_SECONDS:
        st.warning("Bạn gửi hơi nhanh, vui lòng chờ một chút rồi hỏi tiếp.")
        return

    messages = st.session_state["chat_messages"]
    asked = sum(1 for m in messages if m["role"] == "user")
    if asked >= CHAT_MAX_QUESTIONS_PER_SESSION:
        st.warning(
            f"Bạn đã đạt giới hạn {CHAT_MAX_QUESTIONS_PER_SESSION} câu hỏi trong phiên này. "
            "Hãy bấm **Xóa chat** để bắt đầu cuộc trò chuyện mới."
        )
        return
    st.session_state["chat_last_ts"] = now

    # Lớp 1: bộ lọc đầu vào (không gọi AI)
    safe, _reason = chat_guard(user_text)
    if not safe:
        st.session_state["chat_violations"] = st.session_state.get("chat_violations", 0) + 1
        messages.append({"role": "user", "content": "⚠️ (Tin nhắn không phù hợp đã bị chặn)", "blocked": True})
        messages.append({"role": "assistant", "content": CHAT_REFUSAL, "blocked": True})
        st.rerun()

    local_reply = chat_smalltalk_reply(user_text)
    if local_reply:
        messages.append({"role": "user", "content": user_text})
        messages.append({"role": "assistant", "content": local_reply})
        st.rerun()

    messages.append({"role": "user", "content": user_text})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(user_text)

    with st.chat_message("assistant", avatar="🌱"):
        with st.spinner("AI đang trả lời..."):
            blocked = False
            try:
                answer = chat_with_cloudflare(_chat_api_history())
                # Lớp 2: AI tự từ chối bằng mã
                if "NGOAI_CHU_DE" in answer.upper():
                    answer, blocked = CHAT_REFUSAL, True
                # Lớp 3: bộ lọc đầu ra chống lộ hướng dẫn nội bộ
                elif chat_output_leaks(answer):
                    answer, blocked = CHAT_REFUSAL, True
                    st.session_state["chat_violations"] = st.session_state.get("chat_violations", 0) + 1
            except Exception:
                answer, blocked = "⚠️ Xin lỗi, mình chưa trả lời được lúc này. Bạn thử lại sau ít phút nhé.", True
        st.markdown(answer)

    if blocked:
        messages[-1]["blocked"] = True
    messages.append({"role": "assistant", "content": answer, **({"blocked": True} if blocked else {})})
