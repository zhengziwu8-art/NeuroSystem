"""
[🔴 核心] NeuroSystem Streamlit 前端 — 专业版 UI
重要性: ⭐⭐⭐ (用户交互入口)
功能: 登录 + 聊天 + 架构分析 + 设置 + 持久化
"""
import os
import sys
import json
from datetime import datetime
from pathlib import Path

import requests
import streamlit as st
import streamlit.components.v1 as components

# ── 项目根路径 ──
_PROJ_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJ_ROOT))

from src.utils.auth import login as auth_login, register as auth_register, validate_token, logout as auth_logout
from src.utils.persistence import load_conversations, save_conversations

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
    "AL脑区有多少突触",
    "AL脑区的神经递质分布",
    "AL到MB脑区的神经通路有多少条",
    "分析项目的依赖关系",
]

CSS = """
<style>
    :root {
        --bg: #f5f6f8;
        --surface: #ffffff;
        --border: #e4e7ed;
        --text: #1e2028;
        --text2: #8b8fa3;
        --text3: #b0b4c4;
        --accent: #4f6ef7;
        --accent-hover: #3d5bd9;
        --side-bg: #1b1d23;
        --side-border: #2d2f38;
        --side-text: #b8bbcc;
        --r: 10px;
        --rs: 6px;
        --shadow: 0 1px 3px rgba(0,0,0,0.04);
    }
    .stApp { background: var(--bg); }
    section[data-testid="stSidebar"] + div > div:first-child > div:first-child { padding-top: 0 !important; }
    .main > .block-container { padding: 0 1.75rem 4rem !important; max-width: 1100px; }
    [data-testid="stSidebar"] { background: var(--side-bg); border-right: 1px solid var(--side-border); }
    [data-testid="stSidebar"] > div:first-child { max-height: 100vh; overflow-y: auto; }
    [data-testid="stSidebar"] .block-container { padding: 1rem 0.75rem !important; }
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] label { color: var(--side-text) !important; }
    [data-testid="stSidebar"] hr { border-color: var(--side-border); margin: 12px 0; }
    [data-testid="stSidebar"] .stTextInput input { background: #26282e; border: 1px solid var(--side-border); color: #eee; border-radius: var(--rs); }
    [data-testid="stSidebar"] .stTextInput input:focus { border-color: var(--accent); box-shadow: 0 0 0 2px rgba(79,110,247,0.2); }
    [data-testid="stSidebar"] .stButton button { background: transparent; border: none; color: var(--side-text); text-align: left; padding: 5px 10px; border-radius: var(--rs); font-size: 13px; width: 100%; justify-content: flex-start; }
    [data-testid="stSidebar"] .stButton button:hover { background: #26282e; color: #fff; }
    [data-testid="stSidebar"] .stButton button p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    [data-testid="stSidebar"] button[kind="primary"] { background: var(--accent); color: #fff; text-align: center; justify-content: center; border: none; }
    [data-testid="stSidebar"] button[kind="primary"]:hover { background: var(--accent-hover); }
    .brand-header { display: flex; align-items: center; gap: 10px; padding: 0 4px 14px 4px; border-bottom: 1px solid var(--side-border); margin-bottom: 10px; }
    .brand-icon { width: 32px; height: 32px; background: var(--accent); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 700; color: #fff; flex-shrink: 0; }
    .brand-title { font-size: 16px; font-weight: 700; color: #eee; }
    .brand-sub { font-size: 10px; color: #7a7d8f; letter-spacing: 0.5px; text-transform: uppercase; }
    .stTabs { position: sticky; top: 0; z-index: 50; background: var(--bg); padding-top: 0; }
    .stTabs [data-baseweb="tab-list"] { gap: 0; background: #e8eaef; border-radius: var(--r); padding: 3px; margin-bottom: 0; }
    .stTabs [data-baseweb="tab"] { border-radius: var(--rs); padding: 5px 16px; font-size: 13px; font-weight: 500; color: var(--text2); }
    .stTabs [aria-selected="true"] { background: #fff; color: var(--text); box-shadow: var(--shadow); }
    .stTabs [data-baseweb="tab-panel"] { padding-top: 10px; }
    .chat-topbar { background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 12px 18px; display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
    .chat-topbar-start h2 { font-size: 17px; font-weight: 600; color: var(--text); margin: 0; }
    .chat-topbar-start p { font-size: 12px; color: var(--text2); margin: 1px 0 0 0; }
    .status-badge { display: inline-flex; align-items: center; gap: 5px; padding: 3px 10px; border-radius: 20px; font-size: 11px; font-weight: 500; }
    .status-badge.online { background: #e6f7e6; color: #1a7d1a; }
    .status-badge.offline { background: #fde8e8; color: #b91c1c; }
    [data-testid="stChatMessage"] { background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 8px 14px; margin-bottom: 8px; box-shadow: var(--shadow); }
    [data-testid="stChatMessage"][aria-label="Chat message from user"] { background: #f0f3fe; border-color: #d5defa; }
    [data-testid="stChatMessage"] code { background: #f0f1f3; padding: 1px 5px; border-radius: 3px; font-size: 13px; color: #e44; }
    [data-testid="stChatMessage"] pre code { background: #f5f6f8; display: block; padding: 12px; border-radius: var(--rs); color: var(--text); }
    .msg-actions { display: flex; gap: 4px; padding: 2px 0 0 0; }
    .msg-actions button { background: transparent; border: none; color: var(--text3); cursor: pointer; padding: 2px 8px; border-radius: var(--rs); font-size: 12px; line-height: 1; }
    .msg-actions button:hover { background: #f0f1f3; color: var(--text2); }
    .welcome-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 24px 20px; text-align: center; margin-bottom: 16px; }
    .welcome-card h3 { font-size: 18px; font-weight: 600; color: var(--text); margin: 0 0 6px 0; }
    .welcome-card p { color: var(--text2); font-size: 13px; margin: 0; }
    .info-panel { background: var(--surface); border: 1px solid var(--border); border-radius: var(--r); padding: 14px 16px; margin-bottom: 12px; }
    .info-panel h4 { font-size: 13px; font-weight: 600; color: var(--text); margin: 0 0 8px 0; }
    .info-row { display: flex; justify-content: space-between; padding: 4px 0; font-size: 12px; border-bottom: 1px solid #f0f1f3; }
    .info-row:last-child { border-bottom: none; }
    .info-row .label { color: var(--text2); }
    .info-row .value { color: var(--text); font-weight: 500; }
    [data-testid="stBottom"] { background: var(--surface); border-top: 1px solid var(--border); padding: 6px 0; z-index: 99; }
    [data-testid="stBottom"] > div { max-width: 1100px; margin: 0 auto; padding: 0 1.75rem; }
    .stChatInputContainer { border: 1px solid var(--border) !important; border-radius: var(--r) !important; background: var(--surface) !important; }
    .stChatInputContainer:focus-within { border-color: var(--accent) !important; box-shadow: 0 0 0 2px rgba(79,110,247,0.12) !important; }
    ::-webkit-scrollbar { width: 5px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: #d0d2d9; border-radius: 3px; }
</style>
"""

# ═══════════════════════════════════════════════════════════
#  登录页面
# ═══════════════════════════════════════════════════════════

def render_login_page():
    """登录/注册页面（使用 st.empty 容器确保 rerun 时完全销毁）"""
    login_container = st.empty()
    with login_container.container():
        st.markdown('<div style="max-width:400px;margin:80px auto;">', unsafe_allow_html=True)
        st.markdown('<div style="text-align:center;font-size:48px;margin-bottom:10px;">🧬</div>', unsafe_allow_html=True)
        st.markdown("<h1 style='text-align:center;font-size:24px;'>NeuroSystem</h1>", unsafe_allow_html=True)
        st.markdown("<p style='text-align:center;color:#8b8fa3;margin-bottom:30px;'>神经科学 AI Agent 系统</p>", unsafe_allow_html=True)

        tab_log, tab_reg = st.tabs(["登录", "注册"])
        with tab_log:
            with st.form("login_form"):
                u = st.text_input("用户名", placeholder="输入用户名")
                p = st.text_input("密码", type="password", placeholder="输入密码")
                if st.form_submit_button("登录", use_container_width=True, type="primary"):
                    if u and p:
                        result = auth_login(u, p)
                        if result["success"]:
                            st.session_state.user = u
                            st.session_state.session_token = result.get("token", "")
                            # 把 token 写入 URL 参数，刷新后自动恢复
                            st.query_params["token"] = result.get("token", "")
                            st.rerun()
                        else:
                            st.error(result.get("error", "登录失败"))
                    else:
                        st.warning("请输入用户名和密码")

        with tab_reg:
            with st.form("reg_form"):
                u2 = st.text_input("用户名", placeholder="新用户名")
                p2 = st.text_input("密码", type="password", placeholder="设置密码")
                p2c = st.text_input("确认密码", type="password", placeholder="再次输入密码")
                if st.form_submit_button("注册", use_container_width=True):
                    if u2 and p2:
                        if p2 != p2c:
                            st.error("两次密码不一致")
                        else:
                            result = auth_register(u2, p2)
                            if result["success"]:
                                st.success("注册成功，请登录")
                            else:
                                st.error(result.get("error", "注册失败"))
                    else:
                        st.warning("请填写完整信息")
        st.markdown("</div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
#  状态管理
# ═══════════════════════════════════════════════════════════

def make_conversation(title: str = "新对话") -> dict:
    cid = datetime.now().strftime("%Y%m%d%H%M%S%f")
    return {"id": cid, "title": title, "created_at": datetime.now().strftime("%m-%d %H:%M"), "messages": []}

def init_state():
    # ── 会话恢复：检查 URL 参数中的 token ──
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
    if "data_source" not in st.session_state:
        st.session_state.data_source = "auto"  # auto / mysql / cave

    # 尝试从 URL 参数恢复会话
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

def api_get_settings() -> dict:
    """获取后端可配置设置"""
    try:
        r = requests.get(f"{API_URL}/settings", timeout=5)
        return r.json() if r.status_code == 200 else {"settings": {}}
    except Exception:
        return {"settings": {}}

def api_update_settings(updates: dict) -> dict:
    """更新后端设置"""
    try:
        r = requests.post(f"{API_URL}/settings", json={"updates": updates}, timeout=10)
        return r.json() if r.status_code == 200 else {"status": "error"}
    except Exception as e:
        return {"status": "error", "detail": str(e)}

def api_post_query(query: str, session_id: str, source: str = None, mysql_table: str = None) -> dict:
    """发送查询请求。MySQL 新表查询不设超时，其余查询使用后端设置的超时值。"""
    try:
        payload = {"query": query, "session_id": session_id}
        if source and source != "auto":
            payload["source"] = source
        if mysql_table:
            payload["mysql_table"] = mysql_table
        # 获取超时设置：MySQL 新表不设超时，其余使用 API_QUERY_TIMEOUT
        cfg = api_get_settings().get("settings", {})
        default_timeout = cfg.get("API_QUERY_TIMEOUT", 180)
        actual_timeout = None if source == "mysql" and mysql_table == "new" else default_timeout
        r = requests.post(f"{API_URL}/query", json=payload, timeout=actual_timeout)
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
    src = st.session_state.get("data_source", "auto")
    tbl = st.session_state.get("mysql_table") if src == "mysql" else None
    with st.spinner(f"查询中 ({src})..."):
        result = api_post_query(query, conv["id"], source=src, mysql_table=tbl)
    conv["messages"].append({
        "role": "assistant",
        "content": result.get("response", result.get("message", "")),
        "data": result.get("data", result),
        "source_label": src,
        "mysql_table": tbl if src == "mysql" else None,
    })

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
            # 数据源标签
            if msg["role"] == "assistant" and msg.get("source_label"):
                src = msg["source_label"]
                label_map = {"auto": "自动", "mysql": "MySQL", "cave": "CAVE"}
                tbl_label = ""
                if msg.get("mysql_table"):
                    tbl_label = " | 新表" if msg["mysql_table"] == "new" else " | 旧表"
                st.caption(f"🔹 数据源: {label_map.get(src, src)}{tbl_label}")
            # 安全渲染：将 __INVALID__ / __UNSUPPORTED__ 转换为可读消息
            content = msg["content"]
            if content in ("__INVALID__", "__UNSUPPORTED__"):
                content = "⚠️ 无法处理该查询。请尝试更明确的描述，例如「connection 表有多少条记录？」"
            elif content.startswith("__"):
                content = content.replace("__", "")
            st.markdown(content)
            _render_data(msg.get("data"))
    
    # 数据源切换 — 放在输入框上方
    c_ds1, c_ds2, c_ds3 = st.columns([2, 2, 6])
    with c_ds1:
        src = st.radio("数据源", ["自动", "MySQL", "CAVE"], index=0, key="src_radio",
                        horizontal=True,
                        help="自动: LLM智能选择 | MySQL: 本地数据库 | CAVE: FlyWire实时API")
        st.session_state.data_source = {"自动": "auto", "MySQL": "mysql", "CAVE": "cave"}[src]
    with c_ds2:
        if src == "MySQL":
            tbl = st.radio("", ["旧表(105万)", "新表(2200万)"], index=1, horizontal=True,
                           help="旧表: connection(已过滤) | 新表: connections_no_threshold(全覆盖)")
            st.session_state.mysql_table = {"旧表(105万)": "old", "新表(2200万)": "new"}[tbl]
            st.caption(f"📊 使用 {tbl.replace('旧表','connection').replace('新表','connections_no_threshold')}")
        elif src == "CAVE":
            st.caption("🌐 FlyWire 脑区/递质/分类")
        else:
            st.caption("🤖 LLM 智能路由")
    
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
    st.markdown('<div class="chat-topbar"><div class="chat-topbar-start"><h2>设置</h2><p>系统配置 · 可调参数 · 账户 · 关于</p></div></div>', unsafe_allow_html=True)
    
    # ── 账户信息 ──
    user = st.session_state.get("user", "未知")
    st.markdown(f'<div class="info-panel"><h4>👤 账户</h4><div class="info-row"><span class="label">当前用户</span><span class="value">{user}</span></div>', unsafe_allow_html=True)
    if st.button("🚪 退出登录", use_container_width=True):
        # 清除会话 token
        if st.session_state.get("session_token"):
            auth_logout(st.session_state.session_token)
        for k in ["user", "session_token", "conversations", "current_conversation_id", "conversations_loaded"]:
            st.session_state.pop(k, None)
        st.query_params.clear()
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
    
    # ── 可调参数 ──
    cfg = api_get_settings().get("settings", {})
    st.markdown('<div class="info-panel"><h4>⚙️ 可调参数</h4>', unsafe_allow_html=True)
    
    changed = {}
    col1, col2 = st.columns(2)
    with col1:
        timeout_val = st.number_input("查询超时 (秒)", value=cfg.get("API_QUERY_TIMEOUT", 180), min_value=30, max_value=7200, step=30, help="非MySQL新表模式的查询超时")
        if timeout_val != cfg.get("API_QUERY_TIMEOUT"):
            changed["API_QUERY_TIMEOUT"] = timeout_val
        retries_val = st.number_input("最大重试次数", value=cfg.get("COORDINATOR_MAX_RETRIES", 3), min_value=1, max_value=10, step=1, help="Agent 自省重试次数")
        if retries_val != cfg.get("COORDINATOR_MAX_RETRIES"):
            changed["COORDINATOR_MAX_RETRIES"] = retries_val
        cave_limit = st.number_input("CAVE 查询行数", value=cfg.get("CAVE_QUERY_LIMIT", 200000), min_value=1000, max_value=1000000, step=10000, help="CAVE 神经纤维网查询行数上限")
        if cave_limit != cfg.get("CAVE_QUERY_LIMIT"):
            changed["CAVE_QUERY_LIMIT"] = cave_limit
    with col2:
        max_rows = st.number_input("SQL 最大返回行", value=cfg.get("SQL_MAX_ROWS", 100), min_value=10, max_value=1000, step=10, help="SQL 查询最多返回的行数")
        if max_rows != cfg.get("SQL_MAX_ROWS"):
            changed["SQL_MAX_ROWS"] = max_rows
        cache_ttl = st.number_input("Schema 缓存 (秒)", value=cfg.get("DB_SCHEMA_CACHE_TTL", 300), min_value=30, max_value=7200, step=30, help="数据库结构描述缓存时间")
        if cache_ttl != cfg.get("DB_SCHEMA_CACHE_TTL"):
            changed["DB_SCHEMA_CACHE_TTL"] = cache_ttl
        temp_val = st.number_input("LLM 温度", value=cfg.get("TEMPERATURE", 0.1), min_value=0.0, max_value=2.0, step=0.05, format="%.2f", help="LLM 采样温度 (NL2SQL 强制为 0)")
        if temp_val != cfg.get("TEMPERATURE"):
            changed["TEMPERATURE"] = temp_val
    
    if changed:
        if st.button("💾 保存设置", type="primary", use_container_width=True):
            result = api_update_settings(changed)
            if result.get("status") == "success":
                st.success(f"已更新: {', '.join(result.get('updated', []))}")
                st.rerun()
            else:
                st.error(f"保存失败: {result.get('detail', '')}")
    
    st.markdown("</div>", unsafe_allow_html=True)
    
    # ── 环境信息 ──
    st.markdown('<div class="info-panel">', unsafe_allow_html=True)
    st.markdown("#### ℹ️ 环境信息")
    st.markdown(f"**API 地址**: `{API_URL}`")
    st.markdown("**数据栈**: `flywire_fafb_public`")
    st.markdown("**MySQL**: `connection`(105万) + `connections_no_threshold`(2200万)")
    st.markdown(f"**用户**: `{st.session_state.get('user', '未登录')}`")
    st.markdown(f"**对话数**: `{len(st.session_state.get('conversations', []))}`")
    # 从 Chroma 实时读取条数
    try:
        from src.retrieval.memory_store import MemoryStore
        from src.utils.config import settings as s
        mem = MemoryStore(chroma_persist_dir=s.CHROMA_PERSIST_DIR)
        mem_count = mem.count
        st.markdown(f"**Chroma**: `{s.CHROMA_PERSIST_DIR}` ({mem_count} 条记忆)")
    except Exception:
        st.markdown("**Chroma**: `data/chroma`")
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

    # ── 登录检查 ──
    if st.session_state.user is None:
        render_login_page()
        return

    # ── 加载持久化对话 ──
    if "conversations_loaded" not in st.session_state:
        saved = load_conversations(st.session_state.user)
        if saved:
            st.session_state.conversations = saved
            st.session_state.current_conversation_id = saved[0]["id"]
        st.session_state["conversations_loaded"] = True

    render_sidebar()
    tab1, tab2, tab3 = st.tabs(["💬 对话", "📊 分析", "⚙️ 设置"])
    with tab1: render_chat_tab()
    with tab2: render_analysis_tab()
    with tab3: render_settings_tab()

    # ── 持久化保存对话 ──
    if st.session_state.get("user"):
        save_conversations(st.session_state.user, st.session_state.conversations)

if __name__ == "__main__":
    main()
