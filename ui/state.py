from datetime import datetime
import re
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
        "title_origin": "auto",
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
        st.session_state.data_source = "auto"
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
    """Keep a temporary title until the first assistant response is complete."""
    conv.setdefault("title_origin", "auto")


def summarize_conversation_title(conv: dict) -> str:
    """Create a compact keyword title after the first completed exchange."""
    if conv.get("title_origin") == "manual":
        return conv.get("title", "")
    users = [m.get("content", "") for m in conv.get("messages", []) if m.get("role") == "user"]
    assistants = [m.get("content", "") for m in conv.get("messages", []) if m.get("role") == "assistant"]
    if not users or not assistants:
        return conv.get("title", _("new_conversation"))

    text = users[0].strip()
    text = re.sub(r"^(请帮我|帮我|请|麻烦|能否|可以|我想知道)+", "", text)
    text = text.strip(" ，。！？?：:")
    text = re.sub(r"(一下|一下子)$", "", text).strip()
    identifiers = re.findall(r"\d{12,}", text)
    words = re.findall(r"[A-Za-z][A-Za-z0-9_-]*|[\u4e00-\u9fff]{2,8}", text)
    stop = {"当前", "这个", "进行", "需要", "为什么", "怎么样", "如何", "是否"}
    keywords = [word for word in words if word not in stop]
    parts = keywords[:3]
    if identifiers and not any(identifiers[0] in part for part in parts):
        parts.insert(1 if parts else 0, identifiers[0])
    title = (" · ".join(parts) or text)[:30].strip(" ·，。")
    conv["title"] = title or _("new_conversation")
    conv["title_origin"] = "auto"
    return conv["title"]

def rename_conversation(conv_id: str, new_title: str):
    """重命名指定对话。"""
    for conv in st.session_state.conversations:
        if conv["id"] == conv_id and new_title.strip():
            conv["title"] = new_title.strip()[:30]
            conv["title_origin"] = "manual"
            return True
    return False
