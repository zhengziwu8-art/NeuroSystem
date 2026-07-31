"""
NeuroSystem Streamlit 前端 — 主入口
"""
import sys
from pathlib import Path

_PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJ_ROOT))

import streamlit as st
import json

st.set_page_config(
    page_title="NeuroSystem",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={"Get Help": None, "Report a Bug": None, "About": "NeuroSystem v2"},
)

from ui.config import CSS
from ui.i18n import _
from ui.state import init_state, get_current_conversation, update_title
from ui.components import (
    render_login_page,
    render_sidebar,
    render_chat_tab,
    render_analysis_tab,
    render_settings_tab,
)
from src.utils.persistence import load_conversations, save_conversations


def main():
    st.markdown(CSS, unsafe_allow_html=True)
    init_state()

    if st.session_state.user is None:
        render_login_page()
        return

    if "conversations_loaded" not in st.session_state:
        saved = load_conversations(st.session_state.user)
        if saved:
            st.session_state.conversations = saved
            st.session_state.current_conversation_id = saved[0]["id"]
        st.session_state["conversations_loaded"] = True

    render_sidebar()

    inp = st.chat_input(
        placeholder=_("chat_input_placeholder"),
        key="global_chat_input",
        submit_mode="stop",
    )
    if inp:
        # 立即将用户消息加入对话并 rerun，让气泡立刻显示
        conv = get_current_conversation()
        conv["messages"].append({"role": "user", "content": inp})
        update_title(conv)
        st.session_state._awaiting_response = True
        st.rerun()

    st.markdown('<div id="neurosystem-main-tabs-anchor"></div>', unsafe_allow_html=True)
    tab1, tab2, tab3 = st.tabs(
        [_("tab_chat"), _("tab_analysis"), _("tab_settings")],
        on_change="rerun",
    )
    if tab1.open:
        with tab1:
            render_chat_tab()
    if tab2.open:
        with tab2:
            render_analysis_tab()
    if tab3.open:
        with tab3:
            render_settings_tab()

    if st.session_state.get("user"):
        save_conversations(st.session_state.user, st.session_state.conversations)


if __name__ == "__main__":
    main()
