from datetime import datetime
import streamlit as st

from ui.i18n import _
from ui.api_utils import api_get_settings
from src.utils.auth import validate_token


def make_conversation(title: str = None) -> dict:
    if title is None:
        title = _("new_conversation")
    cid = datetime.now().strftime("%Y%m%d%H%M%S%f")
    return {
        "id": cid,
        "title": title,
        "created_at": datetime.now().strftime("%m-%d %H:%M"),
        "messages": [],
    }


def init_state():
    if "user" not in st.session_state:
        st.session_state.user = None
    if "session_token" not in st.session_state:
        st.session_state.session_token = None
    if "conversations" not in st.session_state:
        st.session_state.conversations = [make_conversation()]
    if "current_conversation_id" not in st.session_state:
        st.session_state.current_conversation_id = st.session_state.conversations[0]["id"]
    if "pending_query" not in st.session_state:
        st.session_state.pending_query = None
    if "pending_chat_query" not in st.session_state:
        st.session_state.pending_chat_query = None
    if "data_source" not in st.session_state:
        st.session_state.data_source = "cave"
    if "flywire_visualization" not in st.session_state:
        st.session_state.flywire_visualization = None
    if "_ui_lang" not in st.session_state:
        try:
            _cfg = api_get_settings().get("settings", {})
            st.session_state._ui_lang = _cfg.get("CHART_LANGUAGE", "zh")
        except Exception:
            st.session_state._ui_lang = "zh"

    params = st.query_params
    token = params.get("token")
    if token and st.session_state.user is None:
        username = validate_token(token)
        if username:
            st.session_state.user = username
            st.session_state.session_token = token


def get_current_conversation() -> dict:
    cid = st.session_state.current_conversation_id
    for conv in st.session_state.conversations:
        if conv["id"] == cid:
            return conv
    fb = make_conversation()
    st.session_state.conversations.append(fb)
    st.session_state.current_conversation_id = fb["id"]
    return fb


def update_title(conv: dict):
    if conv["title"] != _("new_conversation"):
        return
    for msg in conv["messages"]:
        if msg["role"] == "user":
            t = msg["content"].strip()
            if t:
                conv["title"] = t[:24] + ("..." if len(t) > 24 else "")
            return

def rename_conversation(conv_id: str, new_title: str):
    """重命名指定对话。"""
    for conv in st.session_state.conversations:
        if conv["id"] == conv_id and new_title.strip():
            conv["title"] = new_title.strip()[:30]
            return True
    return False
