"""
[🔴 核心] NeuroSystem Streamlit 前端 — 专业版 UI
重要性: ⭐⭐⭐ (用户交互入口)
功能: 聊天 + 架构分析面板 + 系统设置
"""
import os
import json
from datetime import datetime

import requests
import streamlit as st
import streamlit.components.v1 as components

# ── 页面配置 ──────────────────────────────────────────────
st.set_page_config(
    page_title="NeuroSystem",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": None,
        "Report a Bug": None,
        "About": "NeuroSystem v2 — Neuroscience LLM Agent",
    },
)

# ── 常量 ──────────────────────────────────────────────────
API_URL = "http://127.0.0.1:8000"

EXAMPLES = [
    "connection 表有多少条记录？",
    "找出发射 GABA 的突触连接",
    "分析项目的依赖关系",
    "什么是突触可塑性？",
]

CSS = """
<style>
    /* ── 全局 ── */
    #root > div:first-child > div:first-child { background: #f8f9fb; }
    .stApp { background: #f8f9fb; }
    .main > .block-container {
        padding: 1.5rem 2rem 5rem 2rem !important;
        max-width: 1200px;
    }

    /* ── 侧栏 ── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1d23 0%, #242830 100%);
        border-right: none;
        z-index: 100;
    }
    [data-testid="stSidebar"] > div:first-child {
        padding-top: 0;
        max-height: 100vh;
        overflow-y: auto;
        scrollbar-width: thin;
    }
    [data-testid="stSidebar"] .block-container {
        padding: 1rem 0.8rem 2rem 0.8rem !important;
    }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label { color: #c8cdd6 !important; }
    [data-testid="stSidebar"] hr { border-color: #383c44; margin: 12px 0; }
    [data-testid="stSidebar"] .stTextInput input {
        background: #2d3139; border: 1px solid #3d424b; color: #e8eaed; border-radius: 8px;
    }
    [data-testid="stSidebar"] .stTextInput input:focus {
        border-color: #5b7cfa; box-shadow: 0 0 0 2px rgba(91,124,250,0.2);
    }
    [data-testid="stSidebar"] .stButton button {
        background: transparent !important;
        border: none !important;
        color: #c8cdd6 !important;
        text-align: left;
        padding: 6px 12px !important;
        border-radius: 8px;
        font-size: 13px;
        transition: all 0.15s;
        width: 100%;
        justify-content: flex-start;
    }
    [data-testid="stSidebar"] .stButton button:hover {
        background: #2d3139 !important;
        color: #fff !important;
    }
    /* 新对话按钮保留主题色 */
    [data-testid="stSidebar"] button[kind="primary"] {
        background: linear-gradient(135deg, #5b7cfa, #7c5cf9) !important;
        color: #fff !important;
        text-align: center !important;
        justify-content: center !important;
        border: none !important;
    }
    [data-testid="stSidebar"] button[kind="primary"]:hover {
        background: linear-gradient(135deg, #4a6be9, #6b4be8) !important;
    }

    /* ── 品牌区 ── */
    .brand-header {
        display: flex; align-items: center; gap: 10px;
        padding: 0 4px 16px 4px; border-bottom: 1px solid #383c44; margin-bottom: 12px;
    }
    .brand-icon {
        width: 36px; height: 36px;
        background: linear-gradient(135deg, #5b7cfa, #8b6cf9);
        border-radius: 10px; display: flex; align-items: center; justify-content: center;
        font-size: 20px; font-weight: 700; color: #fff; flex-shrink: 0;
    }
    .brand-title { font-size: 17px; font-weight: 700; color: #e8eaed; letter-spacing: 0.3px; }
    .brand-sub { font-size: 11px; color: #8b909e; letter-spacing: 0.5px; text-transform: uppercase; }

    /* ── 聊天顶栏 ── */
    .chat-topbar {
        background: #fff; border: 1px solid #e6e9f0; border-radius: 12px;
        padding: 14px 20px; margin-bottom: 14px;
        display: flex; justify-content: space-between; align-items: center;
    }
    .chat-topbar-start h2 { font-size: 18px; font-weight: 600; color: #1a1d23; margin: 0; }
    .chat-topbar-start p { font-size: 13px; color: #6b7280; margin: 2px 0 0 0; }
    .status-badge { display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 500; }
    .status-badge.online { background: #e6f7e6; color: #1a7d1a; }
    .status-badge.offline { background: #fde8e8; color: #b91c1c; }

    /* ── 聊天消息 ── */
    [data-testid="stChatMessage"] {
        background: #fff; border: 1px solid #e6e9f0; border-radius: 12px;
        padding: 8px 16px; margin-bottom: 10px;
    }
    [data-testid="stChatMessage"][aria-label="Chat message from user"] {
        background: #f0f4ff; border-color: #d0dbff;
    }
    /* 消息内容中的代码块 */
    [data-testid="stChatMessage"] code {
        background: #f3f4f6; padding: 2px 6px; border-radius: 4px; font-size: 13px;
    }

    /* ── 欢迎卡片 ── */
    .welcome-card {
        background: #fff; border: 1px solid #e6e9f0; border-radius: 12px;
        padding: 28px 20px; text-align: center; margin-bottom: 20px;
    }
    .welcome-card h3 { font-size: 20px; font-weight: 600; color: #1a1d23; margin: 0 0 8px 0; }
    .welcome-card p { color: #6b7280; font-size: 14px; margin: 0 0 20px 0; }

    /* ── 信息面板 ── */
    .info-panel {
        background: #fff; border: 1px solid #e6e9f0; border-radius: 12px;
        padding: 16px 20px; margin-bottom: 14px;
    }
    .info-panel h4 { font-size: 14px; font-weight: 600; color: #1a1d23; margin: 0 0 10px 0; }
    .info-row {
        display: flex; justify-content: space-between; padding: 5px 0;
        font-size: 13px; border-bottom: 1px solid #f3f4f6;
    }
    .info-row:last-child { border-bottom: none; }
    .info-row .label { color: #6b7280; }
    .info-row .value { color: #1a1d23; font-weight: 500; }

    /* ── 固定顶部栏 ── */
    .stTabs {
        position: sticky;
        top: 0;
        z-index: 50;
        background: #f8f9fb;
        padding-top: 4px;
    }
    /* Tab 按钮行 */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0; background: #f3f4f6; border-radius: 10px; padding: 4px;
        margin-bottom: 0;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px; padding: 6px 20px; font-size: 13px;
        font-weight: 500; color: #6b7280;
    }
    .stTabs [aria-selected="true"] {
        background: #fff; color: #1a1d23; box-shadow: 0 1px 3px rgba(0,0,0,0.08);
    }
    /* Tab 内容区可滚动 */
    .stTabs [data-baseweb="tab-panel"] {
        padding-top: 12px;
    }
    /* 聊天顶栏也跟着固定 */
    .stTabs .chat-topbar {
        position: sticky;
        top: 52px;
        z-index: 49;
        background: #fff;
        margin-bottom: 14px;
    }

    /* ── 底部聊天输入框 ── */
    [data-testid="stBottom"] {
        background: #fff;
        border-top: 1px solid #e6e9f0;
        padding: 8px 0;
        z-index: 99;
    }
    [data-testid="stBottom"] > div {
        max-width: 1200px;
        margin: 0 auto;
        padding: 0 2rem;
    }
    /* 底部分隔线后的按钮区 */
    .stChatInputContainer {
        border: 1px solid #d1d5db !important;
        border-radius: 10px !important;
    }
    .stChatInputContainer:focus-within {
        border-color: #5b7cfa !important;
        box-shadow: 0 0 0 2px rgba(91,124,250,0.15) !important;
    }

    /* ── 滚动条美化 ── */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: #d1d5db; border-radius: 3px; }
    ::-webkit-scrollbar-thumb:hover { background: #9ca3af; }
</style>
"""

# ═══════════════════════════════════════════════════════════
#  状态管理
# ═══════════════════════════════════════════════════════════

def make_conversation(title: str = "新对话") -> dict:
    cid = datetime.now().strftime("%Y%m%d%H%M%S%f")
    return {"id": cid, "title": title, "created_at": datetime.now().strftime("%m-%d %H:%M"), "messages": []}

def init_state():
    if "conversations" not in st.session_state:
        st.session_state.conversations = [make_conversation()]
    if "current_conversation_id" not in st.session_state:
        st.session_state.current_conversation_id = st.session_state.conversations[0]["id"]
    if "pending_query" not in st.session_state:
        st.session_state.pending_query = None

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
    if conv["title"] != "新对话":
        return
    for msg in conv["messages"]:
        if msg["role"] == "user":
            t = msg["content"].strip()
            if t:
                conv["title"] = t[:24] + ("..." if len(t) > 24 else "")
            return

# ═══════════════════════════════════════════════════════════
#  API 通信
# ═══════════════════════════════════════════════════════════

def api_get_health() -> dict:
    try:
        r = requests.get(f"{API_URL}/health", timeout=3)
        return r.json() if r.status_code == 200 else {"status": "error"}
    except Exception:
        return {"status": "unreachable"}

def api_post_query(query: str, session_id: str) -> dict:
    try:
        r = requests.post(f"{API_URL}/query", json={"query": query, "session_id": session_id}, timeout=180)
        return r.json() if r.status_code == 200 else {"response": f"服务器错误 ({r.status_code})", "task_type": "error"}
    except requests.exceptions.ConnectionError:
        return {"response": "无法连接到后端，请运行 `python main.py api`", "task_type": "error"}
    except Exception as e:
        return {"response": f"请求失败: {e}", "task_type": "error"}

def api_post_analyze() -> dict:
    try:
        r = requests.post(f"{API_URL}/analyze", timeout=120)
        return r.json() if r.status_code == 200 else {"status": "error", "response": f"服务器错误 ({r.status_code})"}
    except Exception as e:
        return {"status": "error", "response": str(e)}

# ═══════════════════════════════════════════════════════════
#  渲染组件
# ═══════════════════════════════════════════════════════════

def render_sidebar():
    with st.sidebar:
        st.markdown(
            '<div class="brand-header">'
            '<div class="brand-icon">N</div>'
            '<div class="brand-text">'
            '<div class="brand-title">NeuroSystem</div>'
            '<div class="brand-sub">Neuroscience AI Agent</div>'
            "</div></div>",
            unsafe_allow_html=True,
        )
        if st.button("＋ 新对话", use_container_width=True, type="primary"):
            new_c = make_conversation()
            st.session_state.conversations.insert(0, new_c)
            st.session_state.current_conversation_id = new_c["id"]
            st.rerun()
        search = st.text_input("搜索", placeholder="搜索历史对话…", label_visibility="collapsed")
        st.markdown('<div style="font-size:12px;color:#8b909e;margin:8px 0 4px 0;">历史记录</div>', unsafe_allow_html=True)
        for conv in st.session_state.conversations:
            if search and search.lower() not in conv["title"].lower():
                continue
            active = conv["id"] == st.session_state.current_conversation_id
            prefix = "● " if active else "○ "
            if st.button(prefix + conv["title"], key=f"conv_{conv['id']}", use_container_width=True):
                st.session_state.current_conversation_id = conv["id"]
                st.rerun()
        st.markdown("---")
        health = api_get_health()
        badge = '<span class="status-badge online">● 后端已连接</span>' if health.get("status") == "healthy" else '<span class="status-badge offline">● 后端未连接</span>'
        st.markdown(badge, unsafe_allow_html=True)

def process_query(query: str, conv: dict):
    conv["messages"].append({"role": "user", "content": query})
    update_title(conv)
    with st.spinner(""):
        result = api_post_query(query, conv["id"])
    conv["messages"].append({"role": "assistant", "content": result.get("response", result.get("message", "")), "data": result.get("data", result)})

def render_chat_tab():
    conv = get_current_conversation()
    health = api_get_health()
    status_html = '<span class="status-badge online">● 在线</span>' if health.get("status") == "healthy" else '<span class="status-badge offline">● 离线</span>'
    st.markdown(
        f'<div class="chat-topbar"><div class="chat-topbar-start"><h2>对话</h2><p>FlyWire 查询 · Brian2 仿真 · 架构分析</p></div>{status_html}</div>',
        unsafe_allow_html=True,
    )
    if not conv["messages"]:
        st.markdown(
            '<div class="welcome-card"><h3>🧬 NeuroSystem</h3>'
            "<p>神经科学 AI 助手 — 输入自然语言查询 FlyWire 连接组、生成仿真代码或分析项目结构</p></div>",
            unsafe_allow_html=True,
        )
        cols = st.columns(2)
        for i, ex in enumerate(EXAMPLES):
            with cols[i % 2]:
                if st.button(ex, key=f"ex_{i}", use_container_width=True):
                    st.session_state.pending_query = ex
    for msg in conv["messages"]:
        avatar = "🧬" if msg["role"] == "assistant" else "👤"
        with st.chat_message(msg["role"], avatar=avatar):
            # 安全渲染：将 __INVALID__ / __UNSUPPORTED__ 转换为可读消息
            content = msg["content"]
            if content in ("__INVALID__", "__UNSUPPORTED__"):
                content = "⚠️ 无法处理该查询。请尝试更明确的描述，例如「connection 表有多少条记录？」"
            elif content.startswith("__"):
                content = content.replace("__", "")
            st.markdown(content)
            _render_data(msg.get("data"))
    inp = st.chat_input("输入您的查询…")
    if inp:
        process_query(inp, conv)
        st.rerun()
    if st.session_state.pending_query:
        pq = st.session_state.pending_query
        st.session_state.pending_query = None
        process_query(pq, conv)
        st.rerun()
    st.markdown("---")
    c1, c2, c3, _ = st.columns([1, 1, 1, 3])
    with c1:
        if st.button("清空会话", use_container_width=True):
            conv["messages"] = []; conv["title"] = "新对话"; st.rerun()
    with c2:
        payload = json.dumps(conv, ensure_ascii=False, indent=2)
        st.download_button("导出对话", data=payload, file_name=f"chat_{conv['id'][:8]}.json", mime="application/json", use_container_width=True)
    with c3:
        st.markdown(f'<div style="font-size:11px;color:#9ca3af;padding-top:6px;">会话 {conv["id"][:8]} · {conv["created_at"]}</div>', unsafe_allow_html=True)

def render_analysis_tab():
    st.markdown('<div class="chat-topbar"><div class="chat-topbar-start"><h2>项目分析</h2><p>架构报告 · 代码索引 · 系统状态</p></div></div>', unsafe_allow_html=True)
    col_left, col_right = st.columns([1, 1])
    with col_left:
        st.markdown('<div class="info-panel"><h4>📊 系统状态</h4>', unsafe_allow_html=True)
        health = api_get_health()
        st.markdown(f'<div class="info-row"><span class="label">API 服务</span><span class="value">{"🟢 运行中" if health.get("status") == "healthy" else "🔴 离线"}</span></div>', unsafe_allow_html=True)
        if health.get("services"):
            agents = health["services"].get("agents", {})
            for name, info in agents.items():
                st.markdown(f'<div class="info-row"><span class="label">Agent: {name}</span><span class="value">{info["status"]}</span></div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
        st.markdown('<div class="info-panel"><h4>⚙️ 操作</h4>', unsafe_allow_html=True)
        if st.button("🔄 重新索引代码", use_container_width=True):
            with st.spinner("正在重建索引…"):
                try:
                    r = requests.post(f"{API_URL}/reindex", json={"rebuild_code": True}, timeout=300)
                    st.success("索引重建完成" if r.status_code == 200 else f"失败: {r.status_code}")
                except Exception as e:
                    st.error(f"请求失败: {e}")
        if st.button("📋 生成架构报告", use_container_width=True):
            with st.spinner("正在分析项目结构…"):
                result = api_post_analyze()
                if result.get("status") == "success":
                    st.session_state["analysis_report"] = result.get("response", "")
                    st.success("报告已生成，请查看右侧面板")
                else:
                    st.error(f"分析失败: {result.get('response', '')}")
        st.markdown("</div>", unsafe_allow_html=True)
    with col_right:
        report = st.session_state.get("analysis_report", "")
        if report:
            with st.expander("📄 架构分析报告", expanded=True):
                st.markdown(report)
        else:
            st.info("点击左侧「生成架构报告」按钮查看项目分析")

def render_settings_tab():
    st.markdown('<div class="chat-topbar"><div class="chat-topbar-start"><h2>设置</h2><p>系统配置 · 关于</p></div></div>', unsafe_allow_html=True)
    st.markdown('<div class="info-panel">', unsafe_allow_html=True)
    st.markdown("#### 关于 NeuroSystem")
    st.markdown("**版本**: v2.0")
    st.markdown("**引擎**: DeepSeek LLM + CAVEclient + Brian2")
    st.markdown("**功能**: 自然语言 SQL · FlyWire 连接组 · Brian2 仿真 · 架构分析")
    st.markdown("---")
    st.markdown("#### 环境信息")
    st.markdown(f"**API 地址**: `{API_URL}`")
    st.markdown("**数据栈**: `flywire_fafb_production`")
    st.markdown("</div>", unsafe_allow_html=True)

def _render_data(data: dict):
    if not data:
        return
    if data.get("neuroglancer_url"):
        st.markdown(f"🔗 [在 Neuroglancer 中查看]({data['neuroglancer_url']})")
    if data.get("code"):
        with st.expander("📄 Brian2 仿真代码"):
            st.code(data["code"], language="python")
        if data.get("filepath"):
            st.caption(f"保存: `{data['filepath']}`")
    if data.get("html_path") and os.path.exists(data["html_path"]):
        with st.expander("🎨 3D 可视化"):
            with open(data["html_path"], "r", encoding="utf-8") as f:
                components.html(f.read(), height=500, scrolling=True)
    if data.get("partners"):
        st.metric("连接数", len(data["partners"]))

# ═══════════════════════════════════════════════════════════
#  主入口
# ═══════════════════════════════════════════════════════════

def main():
    st.markdown(CSS, unsafe_allow_html=True)
    init_state()
    render_sidebar()
    tab1, tab2, tab3 = st.tabs(["💬 对话", "📊 分析", "⚙️ 设置"])
    with tab1: render_chat_tab()
    with tab2: render_analysis_tab()
    with tab3: render_settings_tab()

if __name__ == "__main__":
    main()
