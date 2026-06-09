"""Streamlit 前端应用 - DeepSeek 风格改版"""
import os
import json
from datetime import datetime

import requests
import streamlit as st
import streamlit.components.v1 as components

# 页面配置
st.set_page_config(
    page_title="神经科学 LLM Agent",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# API 地址
API_URL = "http://127.0.0.1:8000"

# 示例问题
EXAMPLES = [
    "查询神经元 720575940621039145 的下游连接",
    "为神经元 720575940621039145 生成仿真代码",
    "分析神经元 720575940621039145 的连接特性",
    "给我神经元 720575940621039145 的 Neuroglancer 链接",
    "什么是突触可塑性？",
    "解释果蝇蘑菇体的功能",
]


def inject_styles():
    """注入整体样式，模拟 DeepSeek 的侧栏 + 对话区布局。"""
    st.markdown(
        """
        <style>
            .stApp {
                background: #f5f7fb;
            }
            [data-testid="stSidebar"] {
                background: #ffffff;
                border-right: 1px solid #e8edf5;
            }
            [data-testid="stSidebar"] .block-container {
                padding-top: 1.2rem;
            }
            .block-container {
                padding-top: 1.1rem;
                max-width: 1150px;
            }
            .app-title {
                font-size: 22px;
                font-weight: 700;
                color: #0f172a;
                margin-bottom: 0.2rem;
            }
            .app-subtitle {
                color: #64748b;
                font-size: 14px;
                margin-bottom: 0.8rem;
            }
            .chat-topbar {
                background: #ffffff;
                border: 1px solid #e8edf5;
                border-radius: 14px;
                padding: 12px 16px;
                margin-bottom: 10px;
            }
            .chat-topbar-title {
                font-weight: 600;
                color: #0f172a;
            }
            .chat-topbar-desc {
                color: #64748b;
                font-size: 13px;
            }
            [data-testid="stChatMessage"] {
                background: #ffffff;
                border: 1px solid #e8edf5;
                border-radius: 14px;
                padding: 4px 8px;
                box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
            }
            [data-testid="stChatMessage"][aria-label="Chat message from user"] {
                background: #eef4ff;
                border-color: #d7e5ff;
            }
            .hint-card {
                background: #ffffff;
                border: 1px solid #e8edf5;
                border-radius: 12px;
                padding: 10px 12px;
                margin-bottom: 8px;
            }
            .hint-card-title {
                font-size: 13px;
                color: #64748b;
                margin-bottom: 4px;
            }
            div[data-testid="stExpander"] {
                border: 1px solid #e8edf5;
                border-radius: 10px;
                background: #ffffff;
            }
            .session-badge {
                color: #64748b;
                font-size: 12px;
                margin-top: 6px;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def make_conversation(title: str = "新对话") -> dict:
    """创建会话结构。"""
    conversation_id = datetime.now().strftime("%Y%m%d%H%M%S%f")
    return {
        "id": conversation_id,
        "title": title,
        "created_at": datetime.now().strftime("%m-%d %H:%M"),
        "messages": [],
    }


def init_state():
    """初始化会话状态。"""
    if "conversations" not in st.session_state:
        st.session_state.conversations = [make_conversation()]
    if "current_conversation_id" not in st.session_state:
        st.session_state.current_conversation_id = st.session_state.conversations[0]["id"]
    if "pending_query" not in st.session_state:
        st.session_state.pending_query = None


def get_current_conversation() -> dict:
    """获取当前会话。"""
    current_id = st.session_state.current_conversation_id
    for conv in st.session_state.conversations:
        if conv["id"] == current_id:
            return conv

    fallback = make_conversation()
    st.session_state.conversations.append(fallback)
    st.session_state.current_conversation_id = fallback["id"]
    return fallback


def update_conversation_title(conversation: dict):
    """根据首条用户消息更新会话标题。"""
    if conversation["title"] != "新对话":
        return
    for msg in conversation["messages"]:
        if msg["role"] == "user":
            text = msg["content"].strip()
            if text:
                conversation["title"] = text[:22] + ("..." if len(text) > 22 else "")
            return


def send_query(query: str, session_id: str) -> dict:
    """发送查询到后端。"""
    try:
        response = requests.post(
            f"{API_URL}/query",
            json={"query": query, "session_id": session_id},
            timeout=60,
        )
        if response.status_code == 200:
            return response.json()
        return {"response": f"错误: {response.status_code}", "task_type": "error"}
    except requests.exceptions.ConnectionError:
        return {
            "response": "⚠️ 无法连接到后端服务。请确保已运行 `python main.py api`",
            "task_type": "error",
        }
    except Exception as exc:
        return {"response": f"请求失败: {str(exc)}", "task_type": "error"}


def check_backend_status() -> bool:
    """检查后端状态。"""
    try:
        health = requests.get(f"{API_URL}/health", timeout=2)
        return health.status_code == 200
    except requests.RequestException:
        return False


def display_3d_html(html_path: str):
    """显示 3D 可视化。"""
    if html_path and os.path.exists(html_path):
        with open(html_path, "r", encoding="utf-8") as handle:
            components.html(handle.read(), height=500, scrolling=True)


def render_message_data(data: dict):
    """渲染结构化附加数据。"""
    if not data:
        return

    if data.get("neuroglancer_url"):
        st.markdown(f"🔗 [在 Neuroglancer 中查看]({data['neuroglancer_url']})")

    if data.get("code"):
        with st.expander("📄 生成的 Brian2 代码"):
            st.code(data["code"], language="python")
        if data.get("filepath"):
            st.caption(f"已保存到: `{data['filepath']}`")

    if data.get("html_path"):
        with st.expander("🎨 3D 可视化"):
            display_3d_html(data["html_path"])

    if data.get("circuit_data"):
        circuit = data["circuit_data"]
        col1, col2, col3 = st.columns(3)
        col1.metric("神经元数", circuit.get("neuron_count", 0))
        col2.metric("上游连接", len(circuit.get("upstream", [])))
        col3.metric("下游连接", len(circuit.get("downstream", [])))


def process_query(query: str, conversation: dict):
    """统一处理提问流程。"""
    conversation["messages"].append({"role": "user", "content": query})
    update_conversation_title(conversation)

    with st.spinner("思考中..."):
        result = send_query(query, conversation["id"])

    conversation["messages"].append(
        {
            "role": "assistant",
            "content": result.get("response", result.get("message", "处理完成")),
            "data": result.get("data", result),
        }
    )


def render_sidebar():
    """渲染左侧历史栏。"""
    backend_ok = check_backend_status()
    with st.sidebar:
        st.markdown("### 🧠 NeuroSystem")
        st.caption("DeepSeek 风格交互面板")

        if st.button("➕ 新建对话", use_container_width=True):
            new_conv = make_conversation()
            st.session_state.conversations.insert(0, new_conv)
            st.session_state.current_conversation_id = new_conv["id"]
            st.rerun()

        filter_text = st.text_input("搜索历史对话", placeholder="输入关键词...")

        st.markdown("#### 历史记录")
        for conv in st.session_state.conversations:
            if filter_text and filter_text.lower() not in conv["title"].lower():
                continue
            active = conv["id"] == st.session_state.current_conversation_id
            label = ("● " if active else "○ ") + conv["title"]
            if st.button(label, key=f"conv_{conv['id']}", use_container_width=True):
                st.session_state.current_conversation_id = conv["id"]
                st.rerun()

        st.markdown("---")
        st.caption("后端状态")
        if backend_ok:
            st.success("已连接")
        else:
            st.error("未连接")


def render_main():
    """渲染右侧主聊天区域。"""
    conversation = get_current_conversation()

    st.markdown(
        """
        <div class="chat-topbar">
            <div class="chat-topbar-title">神经科学 LLM Agent</div>
            <div class="chat-topbar-desc">FlyWire 查询 / Brian2 代码 / Neuroglancer 可视化</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not conversation["messages"]:
        st.markdown(
            """
            <div class="hint-card">
                <div class="hint-card-title">欢迎使用</div>
                <div>你可以直接提问，或点击下方示例快速开始。</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns(3)
        for idx, example in enumerate(EXAMPLES):
            with [c1, c2, c3][idx % 3]:
                if st.button(example, key=f"example_{idx}", use_container_width=True):
                    st.session_state.pending_query = example

    for msg in conversation["messages"]:
        avatar = "🧠" if msg["role"] == "assistant" else "🙂"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])
            if msg.get("data"):
                render_message_data(msg["data"])

    input_text = st.chat_input("给 NeuroSystem 发送消息...")
    if input_text:
        process_query(input_text, conversation)
        st.rerun()

    if st.session_state.pending_query:
        pending = st.session_state.pending_query
        st.session_state.pending_query = None
        process_query(pending, conversation)
        st.rerun()

    st.markdown("---")
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if st.button("🗑️ 清空当前会话", use_container_width=True):
            conversation["messages"] = []
            conversation["title"] = "新对话"
            st.rerun()
    with col2:
        export_payload = json.dumps(conversation, ensure_ascii=False, indent=2)
        st.download_button(
            "📥 导出对话",
            data=export_payload,
            file_name=f"chat_{conversation['id']}.json",
            mime="application/json",
            use_container_width=True,
        )
    with col3:
        st.markdown(
            f"<div class='session-badge'>会话 ID: {conversation['id'][:10]}... | 创建时间: {conversation['created_at']}</div>",
            unsafe_allow_html=True,
        )


def main():
    """主应用入口。"""
    inject_styles()
    init_state()
    render_sidebar()
    render_main()


if __name__ == "__main__":
    main()
