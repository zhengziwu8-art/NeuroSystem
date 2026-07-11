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
# 新增：Brian2 仿真 + 3D 可视化测试语句（UI 中无显式按钮，但可直接在输入框输入）
BRIAN2_TEST_QUERIES = [
    "为神经元 720575940613865000 生成仿真代码",
    "仿真神经元 720575940613865000",
]
VIZ3D_TEST_QUERIES = [
    "展示神经元 720575940613865000 的3D形态",
    "可视化 720575940613865000 的神经元结构",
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
    .main > .block-container { padding: 0 1.75rem 12rem !important; max-width: 1100px; }
    div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stToggle"]) { position: relative; z-index: 99999 !important; }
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
    .stTabs { padding-top: 0; }
    .stTabs [data-baseweb="tab-list"] { border-radius: var(--r); padding: 3px; margin-bottom: 0; gap: 0; background: #e8eaef; }
    .stTabs [data-baseweb="tab"] { border-radius: var(--rs); padding: 5px 16px; font-size: 13px; font-weight: 500; color: var(--text2); }
    .stTabs [aria-selected="true"] { background: #fff; color: var(--text); box-shadow: var(--shadow); }
    .stTabs [data-baseweb="tab-panel"] { padding-top: 10px; }
    /* 页面顶部固定层：tab 栏 + topbar — 由 JS 注入 fixed 定位 */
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
    /* ── 底部固定栏：输入框 + 模式按钮 ── */
    /* stBottom 强制固定定位（left 由 JS 动态设置，对齐侧边栏） */
    [data-testid="stBottom"] {
        position: fixed !important;
        bottom: 0 !important;
        right: 0 !important;
        background: var(--surface);
        border-top: 1px solid var(--border);
        padding: 4px 0 6px 0;
        z-index: 9999;
        box-shadow: 0 -2px 10px rgba(0,0,0,0.06);
    }
    [data-testid="stBottom"] > div { max-width: 1100px; margin: 0 auto; padding: 0 1.75rem; }
    /* 主内容区底部留出空间给固定栏 */
    .main > .block-container { padding-bottom: 140px !important; }
    .stChatInputContainer { border: 1px solid var(--border) !important; border-radius: var(--r) !important; background: var(--surface) !important; }
    .stChatInputContainer:focus-within { border-color: var(--accent) !important; box-shadow: 0 0 0 2px rgba(79,110,247,0.12) !important; }

    ::-webkit-scrollbar { width: 5px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: #d0d2d9; border-radius: 3px; }
    /* 语言快速切换 Toggle — 固定定位由 components.html 注入 */
</style>
"""

# ═══════════════════════════════════════════════════════════
#  国际化 — 中英文翻译字典
# ═══════════════════════════════════════════════════════════

L10N = {
    "zh": {
        "tab_chat": "💬 对话",
        "tab_analysis": "📊 分析",
        "tab_settings": "⚙️ 设置",
        "new_chat": "＋ 新对话",
        "search": "搜索",
        "search_placeholder": "搜索历史对话…",
        "history": "历史记录",
        "backend_connected": "● 后端已连接",
        "backend_disconnected": "● 后端未连接",
        "login": "登录",
        "register": "注册",
        "username": "用户名",
        "username_placeholder": "输入用户名",
        "password": "密码",
        "password_placeholder": "输入密码",
        "login_failed": "登录失败",
        "enter_credentials": "请输入用户名和密码",
        "new_username": "新用户名",
        "set_password": "设置密码",
        "confirm_password": "确认密码",
        "confirm_password_placeholder": "再次输入密码",
        "password_mismatch": "两次密码不一致",
        "register_success": "注册成功，请登录",
        "register_failed": "注册失败",
        "fill_all_fields": "请填写完整信息",
        "new_conversation": "新对话",
        "chat_title": "对话",
        "chat_subtitle": "FlyWire 查询 · Brian2 仿真 · 架构分析",
        "online": "● 在线",
        "offline": "● 离线",
        "welcome_title": "🧬 NeuroSystem",
        "welcome_text": "神经科学 AI 助手 — 输入自然语言查询 FlyWire 连接组、生成仿真代码或分析项目结构",
        "data_source": "数据源",
        "auto": "自动",
        "mysql": "MySQL",
        "cave": "CAVE",
        "old_table": "旧表(105万)",
        "new_table": "新表(2200万)",
        "chat_input_placeholder": "输入您的查询…",
        "clear_session": "清空会话",
        "export_chat": "导出对话",
        "session_label": "会话",
        "analysis_title": "项目分析",
        "analysis_subtitle": "架构报告 · 代码索引 · 系统状态",
        "system_status": "📊 系统状态",
        "api_status": "API 服务",
        "running": "🟢 运行中",
        "offline_status": "🔴 离线",
        "operations": "⚙️ 操作",
        "reindex_code": "🔄 重新索引代码",
        "generate_report": "📋 生成架构报告",
        "settings_title": "设置",
        "settings_subtitle": "系统配置 · 可调参数 · 账户 · 关于",
        "account": "👤 账户",
        "current_user": "当前用户",
        "logout": "🚪 退出登录",
        "parameters": "⚙️ 可调参数",
        "query_timeout": "查询超时 (秒)",
        "max_retries": "最大重试次数",
        "cave_query_limit": "CAVE 查询行数",
        "sql_max_rows": "SQL 最大返回行",
        "schema_cache_ttl": "Schema 缓存 (秒)",
        "llm_temperature": "LLM 温度",
        "allow_timeout": "⏱️ 启用超时保护",
        "chart_language": "📊 图表语言",
        "save_settings": "💾 保存设置",
        "env_info": "ℹ️ 环境信息",
        "language_toggle_help": "滑动切换图表语言 — 中文 / English",
        "language_switched": "🌐 已切换为",
        "toast_chinese": "中文",
        "toast_english": "English",
        "source_label_auto": "🔹 数据源: 自动",
        "source_label_mysql": "🔹 数据源: MySQL",
        "source_label_cave": "🔹 数据源: CAVE",
        "table_new": " | 新表",
        "table_old": " | 旧表",
        "unsupported_query": "⚠️ 无法处理该查询。请尝试更明确的描述，例如「connection 表有多少条记录？」",
        "searching": "查询中",
        "searching_auto": "查询中 (自动)...",
        "searching_mysql": "查询中 (MySQL)...",
        "searching_cave": "查询中 (CAVE)...",
        "server_error": "服务器错误",
        "cannot_connect": "无法连接到后端，请运行 `python main.py api`",
        "request_failed": "请求失败",
        "reindexing": "正在重建索引…",
        "reindex_done": "索引重建完成",
        "reindex_failed": "失败",
        "generating_report": "正在分析项目结构…",
        "report_generated": "报告已生成，请查看右侧面板",
        "analysis_failed": "分析失败",
        "saving": "保存中…",
        "saved": "已更新",
        "save_failed": "保存失败",
        "code_expander": "📄 Brian2 仿真代码",
        "viz_3d": "🎨 3D 可视化",
        "saved_to": "保存",
        "neuroglancer_link": "🔗 在 Neuroglancer 中查看",
        "auto_routing": "🤖 LLM 智能路由",
        "loading": "加载中…",
        "header_subtitle": "Neuroscience AI Agent",
        "simulation": "仿真",
        "no_description": "无描述",
    },
    "en": {
        "tab_chat": "💬 Chat",
        "tab_analysis": "📊 Analysis",
        "tab_settings": "⚙️ Settings",
        "new_chat": "＋ New Chat",
        "search": "Search",
        "search_placeholder": "Search conversations…",
        "history": "History",
        "backend_connected": "● Backend Connected",
        "backend_disconnected": "● Backend Offline",
        "login": "Login",
        "register": "Register",
        "username": "Username",
        "username_placeholder": "Enter username",
        "password": "Password",
        "password_placeholder": "Enter password",
        "login_failed": "Login failed",
        "enter_credentials": "Please enter username and password",
        "new_username": "New username",
        "set_password": "Set password",
        "confirm_password": "Confirm password",
        "confirm_password_placeholder": "Re-enter password",
        "password_mismatch": "Passwords do not match",
        "register_success": "Registration successful, please login",
        "register_failed": "Registration failed",
        "fill_all_fields": "Please fill in all fields",
        "new_conversation": "New Conversation",
        "chat_title": "Chat",
        "chat_subtitle": "FlyWire Query · Brian2 Simulation · Code Analysis",
        "online": "● Online",
        "offline": "● Offline",
        "welcome_title": "🧬 NeuroSystem",
        "welcome_text": "Neuroscience AI Assistant — Query FlyWire connectome, generate simulations, or analyze project structure using natural language",
        "data_source": "Data Source",
        "auto": "Auto",
        "mysql": "MySQL",
        "cave": "CAVE",
        "old_table": "Old Table (1.05M)",
        "new_table": "New Table (22.3M)",
        "chat_input_placeholder": "Enter your query…",
        "clear_session": "Clear Chat",
        "export_chat": "Export Chat",
        "session_label": "Session",
        "analysis_title": "Analysis",
        "analysis_subtitle": "Architecture Report · Code Index · System Status",
        "system_status": "📊 System Status",
        "api_status": "API Service",
        "running": "🟢 Running",
        "offline_status": "🔴 Offline",
        "operations": "⚙️ Operations",
        "reindex_code": "🔄 Reindex Code",
        "generate_report": "📋 Generate Report",
        "settings_title": "Settings",
        "settings_subtitle": "Configuration · Parameters · Account · About",
        "account": "👤 Account",
        "current_user": "Current User",
        "logout": "🚪 Logout",
        "parameters": "⚙️ Parameters",
        "query_timeout": "Query Timeout (s)",
        "max_retries": "Max Retries",
        "cave_query_limit": "CAVE Query Limit",
        "sql_max_rows": "SQL Max Rows",
        "schema_cache_ttl": "Schema Cache (s)",
        "llm_temperature": "LLM Temperature",
        "allow_timeout": "⏱️ Timeout Protection",
        "chart_language": "📊 Chart Language",
        "save_settings": "💾 Save Settings",
        "env_info": "ℹ️ Environment Info",
        "language_toggle_help": "Slide to switch chart language — 中文 / English",
        "language_switched": "🌐 Switched to",
        "toast_chinese": "Chinese",
        "toast_english": "English",
        "source_label_auto": "🔹 Source: Auto",
        "source_label_mysql": "🔹 Source: MySQL",
        "source_label_cave": "🔹 Source: CAVE",
        "table_new": " | New Table",
        "table_old": " | Old Table",
        "unsupported_query": "⚠️ Unable to process this query. Try a more specific description.",
        "searching": "Querying",
        "searching_auto": "Querying (Auto)...",
        "searching_mysql": "Querying (MySQL)...",
        "searching_cave": "Querying (CAVE)...",
        "server_error": "Server Error",
        "cannot_connect": "Cannot connect to backend. Please run `python main.py api`",
        "request_failed": "Request failed",
        "reindexing": "Rebuilding index…",
        "reindex_done": "Index rebuilt successfully",
        "reindex_failed": "Failed",
        "generating_report": "Analyzing project structure…",
        "report_generated": "Report generated. See right panel.",
        "analysis_failed": "Analysis failed",
        "saving": "Saving…",
        "saved": "Updated",
        "save_failed": "Save failed",
        "code_expander": "📄 Brian2 Simulation Code",
        "viz_3d": "🎨 3D Visualization",
        "saved_to": "Saved to",
        "neuroglancer_link": "🔗 View in Neuroglancer",
        "auto_routing": "🤖 LLM Smart Routing",
        "loading": "Loading…",
        "header_subtitle": "Neuroscience AI Agent",
        "simulation": "Simulation",
        "no_description": "No description",
    },
}

def _(key: str) -> str:
    """Translate key to current UI language"""
    lang = st.session_state.get("_ui_lang", "zh")
    return L10N.get(lang, L10N["zh"]).get(key, key)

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
        st.markdown(f"<p style='text-align:center;color:#8b8fa3;margin-bottom:30px;'>{_('header_subtitle')}</p>", unsafe_allow_html=True)

        tab_log, tab_reg = st.tabs([_("login"), _("register")])
        with tab_log:
            with st.form("login_form"):
                u = st.text_input(_("username"), placeholder=_("username_placeholder"))
                p = st.text_input(_("password"), type="password", placeholder=_("password_placeholder"))
                if st.form_submit_button(_("login"), use_container_width=True, type="primary"):
                    if u and p:
                        result = auth_login(u, p)
                        if result["success"]:
                            st.session_state.user = u
                            st.session_state.session_token = result.get("token", "")
                            # 把 token 写入 URL 参数，刷新后自动恢复
                            st.query_params["token"] = result.get("token", "")
                            st.rerun()
                        else:
                            st.error(result.get("error", _("login_failed")))
                    else:
                        st.warning(_("enter_credentials"))

        with tab_reg:
            with st.form("reg_form"):
                u2 = st.text_input(_("username"), placeholder=_("new_username"))
                p2 = st.text_input(_("password"), type="password", placeholder=_("set_password"))
                p2c = st.text_input(_("confirm_password"), type="password", placeholder=_("confirm_password_placeholder"))
                if st.form_submit_button(_("register"), use_container_width=True):
                    if u2 and p2:
                        if p2 != p2c:
                            st.error(_("password_mismatch"))
                        else:
                            result = auth_register(u2, p2)
                            if result["success"]:
                                st.success(_("register_success"))
                            else:
                                st.error(result.get("error", _("register_failed")))
                    else:
                        st.warning(_("fill_all_fields"))
        st.markdown("</div>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════
#  状态管理
# ═══════════════════════════════════════════════════════════

def make_conversation(title: str = None) -> dict:
    if title is None: title = _("new_conversation")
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
    if "query_mode" not in st.session_state:
        st.session_state.query_mode = "auto"  # auto / nl2sql / cave / simulation / viz3d / analysis
    if "_ui_lang" not in st.session_state:
        # 从后端读取当前语言设置
        try:
            _cfg = api_get_settings().get("settings", {})
            st.session_state._ui_lang = _cfg.get("CHART_LANGUAGE", "zh")
        except Exception:
            st.session_state._ui_lang = "zh"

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
    if conv["title"] != _("new_conversation"):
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
    """发送查询请求。支持超时开关：ALLOW_TIMEOUT=False 时不限时。"""
    try:
        payload = {"query": query, "session_id": session_id}
        if source and source != "auto":
            payload["source"] = source
        if mysql_table:
            payload["mysql_table"] = mysql_table
        payload["mode"] = st.session_state.get("query_mode", "auto")
        # 获取超时设置
        cfg = api_get_settings().get("settings", {})
        allow_timeout = cfg.get("ALLOW_TIMEOUT", True)
        if not allow_timeout:
            actual_timeout = None  # 不设超时
        elif source == "mysql" and mysql_table == "new":
            actual_timeout = None  # MySQL 新表不设超时
        else:
            actual_timeout = cfg.get("API_QUERY_TIMEOUT", 180)
        r = requests.post(f"{API_URL}/query", json=payload, timeout=actual_timeout)
        return r.json() if r.status_code == 200 else {"response": f"{_('server_error')} ({r.status_code})", "task_type": "error"}
    except requests.exceptions.ConnectionError:
        return {"response": _("cannot_connect"), "task_type": "error"}
    except Exception as e:
        return {"response": f"{_('request_failed')}: {e}", "task_type": "error"}

def api_post_analyze() -> dict:
    try:
        r = requests.post(f"{API_URL}/analyze", timeout=120)
        return r.json() if r.status_code == 200 else {"status": "error", "response": f"{_('server_error')} ({r.status_code})"}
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
        if st.button(_("new_chat"), use_container_width=True, type="primary"):
            new_c = make_conversation()
            st.session_state.conversations.insert(0, new_c)
            st.session_state.current_conversation_id = new_c["id"]
            st.rerun()
        search = st.text_input(_("search"), placeholder=_("search_placeholder"), label_visibility="collapsed")
        st.markdown(f'<div style="font-size:12px;color:#8b909e;margin:8px 0 4px 0;">{_("history")}</div>', unsafe_allow_html=True)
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
        badge = f'<span class="status-badge online">{_("backend_connected")}</span>' if health.get("status") == "healthy" else f'<span class="status-badge offline">{_("backend_disconnected")}</span>'
        st.markdown(badge, unsafe_allow_html=True)

def process_query(query: str, conv: dict):
    conv["messages"].append({"role": "user", "content": query})
    update_title(conv)
    src = st.session_state.get("data_source", "auto")
    tbl = st.session_state.get("mysql_table") if src == "mysql" else None
    mode = st.session_state.get("query_mode", "auto")
    # mode 覆盖数据源选择
    if mode == "nl2sql":
        src = "mysql"
        if not tbl:
            tbl = "new"
    elif mode == "cave":
        src = "cave"
    elif mode == "simulation":
        src = "simulation"
    elif mode == "viz3d":
        src = "viz3d"
    elif mode == "analysis":
        src = "analysis"
    with st.spinner(f"{_('searching')} ({src})..."):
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
    status_html = f'<span class="status-badge online">{_("online")}</span>' if health.get("status") == "healthy" else f'<span class="status-badge offline">{_("offline")}</span>'
    st.markdown(
        f'<div class="chat-topbar"><div class="chat-topbar-start"><h2>{_("chat_title")}</h2><p>{_("chat_subtitle")}</p></div>{status_html}</div>',
        unsafe_allow_html=True,
    )
    if not conv["messages"]:
        st.markdown(
            f'<div class="welcome-card"><h3>{_("welcome_title")}</h3>'
            f'<p>{_("welcome_text")}</p></div>',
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
                label_map = {"auto": _("auto"), "mysql": _("mysql"), "cave": _("cave")}
                tbl_label = ""
                if msg.get("mysql_table"):
                    tbl_label = _("table_new") if msg["mysql_table"] == "new" else _("table_old")
                st.caption(f"🔹 数据源: {label_map.get(src, src)}{tbl_label}")
            # 安全渲染：将 __INVALID__ / __UNSUPPORTED__ 转换为可读消息
            content = msg["content"]
            if content in ("__INVALID__", "__UNSUPPORTED__"):
                content = _("unsupported_query")
            elif content.startswith("__"):
                content = content.replace("__", "")
            st.markdown(content)
            _render_data(msg.get("data"))
    
    # ── 数据源切换 ──
    c_ds1, c_ds2, c_ds3 = st.columns([2, 2, 6])
    with c_ds1:
        src = st.radio(_("data_source"), [_("auto"), _("mysql"), _("cave")], index=0, key="src_radio",
                        horizontal=True,
                        help=f"{_('auto')}: LLM | {_('mysql')}: Local DB | {_('cave')}: FlyWire API")
        st.session_state.data_source = {_("auto"): "auto", _("mysql"): "mysql", _("cave"): "cave"}[src]
    with c_ds2:
        if src == "MySQL":
            tbl = st.radio("", [_("old_table"), _("new_table")], index=1, horizontal=True,
                           help=f"{_('old_table')}: connection | {_('new_table')}: connections_no_threshold")
            st.session_state.mysql_table = {_("old_table"): "old", _("new_table"): "new"}[tbl]
            st.caption(f"📊 {tbl}")
        elif src == "CAVE":
            st.caption("🌐 FlyWire " + _("cave"))
        else:
            st.caption(_("auto_routing"))
    
    # ── 模式化按键 ──
    _current_mode = st.session_state.get("query_mode", "auto")
    modes = [_("auto"), "NL2SQL", "CAVE", _("simulation"), "3D Viz", _("analysis_title")]
    mode_keys = ["auto", "nl2sql", "cave", "simulation", "viz3d", "analysis"]
    cols = st.columns(len(modes))
    for i, (md, mk) in enumerate(zip(modes, mode_keys)):
        with cols[i]:
            active = _current_mode == mk
            btn_type = "primary" if active else "secondary"
            if st.button(md, key=f"mode_{mk}", use_container_width=True, type=btn_type):
                if _current_mode == mk:
                    st.session_state.query_mode = "auto"
                else:
                    st.session_state.query_mode = mk
                st.rerun()
    
    # ── 操作按钮 ──
    st.markdown("---")
    c1, c2, c3, _c4 = st.columns([1, 1, 1, 3])
    with c1:
        if st.button(_("clear_session"), use_container_width=True):
            conv["messages"] = []; conv["title"] = _("new_conversation"); st.rerun()
    with c2:
        payload = json.dumps(conv, ensure_ascii=False, indent=2)
        st.download_button(_("export_chat"), data=payload, file_name=f"chat_{conv['id'][:8]}.json", mime="application/json", use_container_width=True)
    with c3:
        st.markdown(f'<div style="font-size:11px;color:#9ca3af;padding-top:6px;">{_("session_label")} {conv["id"][:8]} · {conv["created_at"]}</div>', unsafe_allow_html=True)
    
    # ── 处理来自页面级 st.chat_input 的待处理查询 ──
    if st.session_state.get("pending_chat_query"):
        pq = st.session_state.pending_chat_query
        st.session_state.pending_chat_query = None
        process_query(pq, conv)
        st.rerun()
    if st.session_state.pending_query:
        pq = st.session_state.pending_query
        st.session_state.pending_query = None
        process_query(pq, conv)
        st.rerun()

def render_analysis_tab():
    st.markdown(f'<div class="chat-topbar"><div class="chat-topbar-start"><h2>{_("analysis_title")}</h2><p>{_("analysis_subtitle")}</p></div></div>', unsafe_allow_html=True)
    col_left, col_right = st.columns([1, 1])
    with col_left:
        st.markdown(f'<div class="info-panel"><h4>{_("system_status")}</h4>', unsafe_allow_html=True)
        health = api_get_health()
        st.markdown(f'<div class="info-row"><span class="label">{_("api_status")}</span><span class="value">{"🟢 "+_("running") if health.get("status") == "healthy" else "🔴 "+_("offline_status")}</span></div>', unsafe_allow_html=True)
        if health.get("services"):
            agents = health["services"].get("agents", {})
            for name, info in agents.items():
                st.markdown(f'<div class="info-row"><span class="label">Agent: {name}</span><span class="value">{info["status"]}</span></div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
        st.markdown(f'<div class="info-panel"><h4>{_("operations")}</h4>', unsafe_allow_html=True)
        if st.button(_("reindex_code"), use_container_width=True):
            with st.spinner(_("reindexing")):
                try:
                    r = requests.post(f"{API_URL}/reindex", json={"rebuild_code": True}, timeout=300)
                    st.success(_("reindex_done") if r.status_code == 200 else f"{_('reindex_failed')}: {r.status_code}")
                except Exception as e:
                    st.error(f"{_('request_failed')}: {e}")
        if st.button(_("generate_report"), use_container_width=True):
            with st.spinner(_("generating_report")):
                result = api_post_analyze()
                if result.get("status") == "success":
                    st.session_state["analysis_report"] = result.get("response", "")
                    st.success(_("report_generated"))
                else:
                    st.error(f"{_('analysis_failed')}: {result.get('response', '')}")
        st.markdown("</div>", unsafe_allow_html=True)
    with col_right:
        report = st.session_state.get("analysis_report", "")
        if report:
            with st.expander("📄 " + _("analysis_title"), expanded=True):
                st.markdown(report)
        else:
            st.info(f"{_('analysis_title')}: {_('generate_report')}")

def render_settings_tab():
    st.markdown(f'<div class="chat-topbar"><div class="chat-topbar-start"><h2>{_("settings_title")}</h2><p>{_("settings_subtitle")}</p></div></div>', unsafe_allow_html=True)
    
    # ── 账户信息 ──
    user = st.session_state.get("user", "?")
    st.markdown(f'<div class="info-panel"><h4>{_("account")}</h4><div class="info-row"><span class="label">{_("current_user")}</span><span class="value">{user}</span></div>', unsafe_allow_html=True)
    if st.button(_("logout"), use_container_width=True):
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
    st.markdown(f'<div class="info-panel"><h4>{_("parameters")}</h4>', unsafe_allow_html=True)
    
    changed = {}
    col1, col2 = st.columns(2)
    with col1:
        timeout_val = st.number_input(_("query_timeout"), value=cfg.get("API_QUERY_TIMEOUT", 180), min_value=30, max_value=7200, step=30, help=_("query_timeout"))
        if timeout_val != cfg.get("API_QUERY_TIMEOUT"):
            changed["API_QUERY_TIMEOUT"] = timeout_val
        retries_val = st.number_input(_("max_retries"), value=cfg.get("COORDINATOR_MAX_RETRIES", 3), min_value=1, max_value=10, step=1, help=_("max_retries"))
        if retries_val != cfg.get("COORDINATOR_MAX_RETRIES"):
            changed["COORDINATOR_MAX_RETRIES"] = retries_val
        cave_limit = st.number_input(_("cave_query_limit"), value=cfg.get("CAVE_QUERY_LIMIT", 200000), min_value=1000, max_value=1000000, step=10000, help=_("cave_query_limit"))
        if cave_limit != cfg.get("CAVE_QUERY_LIMIT"):
            changed["CAVE_QUERY_LIMIT"] = cave_limit
    with col2:
        max_rows = st.number_input(_("sql_max_rows"), value=cfg.get("SQL_MAX_ROWS", 100), min_value=10, max_value=1000, step=10, help=_("sql_max_rows"))
        if max_rows != cfg.get("SQL_MAX_ROWS"):
            changed["SQL_MAX_ROWS"] = max_rows
        cache_ttl = st.number_input(_("schema_cache_ttl"), value=cfg.get("DB_SCHEMA_CACHE_TTL", 300), min_value=30, max_value=7200, step=30, help=_("schema_cache_ttl"))
        if cache_ttl != cfg.get("DB_SCHEMA_CACHE_TTL"):
            changed["DB_SCHEMA_CACHE_TTL"] = cache_ttl
        temp_val = st.number_input(_("llm_temperature"), value=cfg.get("TEMPERATURE", 0.1), min_value=0.0, max_value=2.0, step=0.05, format="%.2f", help=_("llm_temperature"))
        if temp_val != cfg.get("TEMPERATURE"):
            changed["TEMPERATURE"] = temp_val
    
    # ── 超时开关 ──
    timeout_on = st.checkbox(
        _("allow_timeout"),
        value=cfg.get("ALLOW_TIMEOUT", True),
        help=("开启后查询超过设定秒数将被终止；关闭后查询不限时等待" if st.session_state.get("_ui_lang", "zh") == "zh"
              else "When ON, queries are killed after the timeout; when OFF, no limit"),
    )
    if timeout_on != cfg.get("ALLOW_TIMEOUT"):
        changed["ALLOW_TIMEOUT"] = timeout_on
    
    # ── 图表语言 ──
    chart_lang = st.selectbox(_("chart_language"), options=["中文 (zh)", "English (en)"], index=0 if cfg.get("CHART_LANGUAGE", "zh") == "zh" else 1, help=_("chart_language"))
    lang_value = "zh" if "zh" in chart_lang else "en"
    if lang_value != cfg.get("CHART_LANGUAGE"):
        changed["CHART_LANGUAGE"] = lang_value
    
    if changed:
        if st.button(_("save_settings"), type="primary", use_container_width=True):
            result = api_update_settings(changed)
            if result.get("status") == "success":
                st.success(f"{_('saved')}: {', '.join(result.get('updated', []))}")
                st.rerun()
            else:
                st.error(f"{_('save_failed')}: {result.get('detail', '')}")
    
    st.markdown("</div>", unsafe_allow_html=True)
    
    # ── 环境信息 ──
    st.markdown('<div class="info-panel">', unsafe_allow_html=True)
    st.markdown(f"#### {_('env_info')}")
    st.markdown(f"**API URL**: `{API_URL}`")
    st.markdown(f"**Datastack**: `flywire_fafb_public`")
    st.markdown(f"**MySQL**: `connection`(1.05M) + `connections_no_threshold`(22.3M)")
    st.markdown(f"**User**: `{st.session_state.get('user', '-')}`")
    st.markdown(f"**Conversations**: `{len(st.session_state.get('conversations', []))}`")
    # 从 Chroma 实时读取条数
    try:
        from src.retrieval.memory_store import MemoryStore
        from src.utils.config import settings as s
        mem = MemoryStore(chroma_persist_dir=s.CHROMA_PERSIST_DIR)
        mem_count = mem.count
        st.markdown(f"**Chroma**: `{s.CHROMA_PERSIST_DIR}` ({mem_count} items)")
    except Exception:
        st.markdown("**Chroma**: `data/chroma` (unavailable)")
    st.markdown("</div>", unsafe_allow_html=True)

def _render_data(data: dict):
    if not data:
        return
    if data.get("neuroglancer_url"):
        st.markdown(f"🔗 [{_('neuroglancer_link')}]({data['neuroglancer_url']})")
    if data.get("code"):
        with st.expander(_("code_expander"), expanded=True):
            st.code(data["code"], language="python")
            st.download_button(
                label="⬇️ Download .py",
                data=data["code"],
                file_name=f"brian2_simulation.py",
                mime="text/x-python",
                use_container_width=True,
                key=f"dl_code_{id(data)}",
            )
        if data.get("filepath"):
            st.caption(f"{_('saved_to')}: `{data['filepath']}`")
    if data.get("html_path") and os.path.exists(data["html_path"]):
        with st.expander(_("viz_3d"), expanded=True):
            with open(data["html_path"], "r", encoding="utf-8") as f:
                components.html(f.read(), height=600, scrolling=True)
    if data.get("partners"):
        st.metric("Connections", len(data["partners"]))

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

    # ── 语言快速切换（固定在顶部 Deploy 右侧）────────────────
    _cur_lang = st.session_state.get("_ui_lang", "zh")
    _is_en = _cur_lang == "en"
    # 用 components.html 注入 JS 到父页面 DOM，创建固定定位的 toggle
    components.html(f"""
<script>
(function(){{
    var d = window.parent.document;
    var existing = d.getElementById('ns-lang-float');
    if (existing) return;
    var css = d.createElement('style');
    css.textContent = `
        #ns-lang-float {{ position:fixed; top:8px; right:72px; z-index:9999999; display:flex; align-items:center; gap:5px; background:rgba(255,255,255,0.94); border:1px solid #e4e7ed; border-radius:20px; padding:3px 12px 3px 14px; font-size:12px; box-shadow:0 2px 10px rgba(0,0,0,0.09); font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; backdrop-filter:blur(8px); -webkit-backdrop-filter:blur(8px); user-select:none; transition:box-shadow .3s; }}
        #ns-lang-float:hover {{ box-shadow:0 4px 16px rgba(0,0,0,0.13); }}
        #ns-lang-float .nsl {{ position:relative; display:inline-block; width:34px; height:18px; cursor:pointer; margin:0 3px; }}
        #ns-lang-float .nsl input {{ opacity:0; width:0; height:0; position:absolute; }}
        #ns-lang-float .nst {{ position:absolute; top:0; left:0; right:0; bottom:0; background:#d0d2d9; border-radius:18px; transition:background .3s; box-shadow:inset 0 1px 3px rgba(0,0,0,0.1); }}
        #ns-lang-float .nsth {{ position:absolute; height:14px; width:14px; top:2px; left:2px; background:#fff; border-radius:50%; transition:transform .3s; box-shadow:0 1px 3px rgba(0,0,0,0.15); }}
        #ns-lang-float .nsz {{ transition:all .25s; }}
    `;
    d.head.appendChild(css);
    var div = d.createElement('div');
    div.id = 'ns-lang-float';
    div.innerHTML = `
        <span class="nsz" id="ns-zh" style="font-weight:{600 if not _is_en else 400};color:{'#4f6ef7' if not _is_en else '#8b8fa3'};">🇨🇳 中文</span>
        <label class="nsl"><input type="checkbox" id="ns-cb" {'checked' if _is_en else ''}>
        <span class="nst" style="background:{'#4f6ef7' if _is_en else '#d0d2d9'};"></span>
        <span class="nsth" style="transform:{'translateX(16px)' if _is_en else 'none'};"></span></label>
        <span class="nsz" id="ns-en" style="font-weight:{600 if _is_en else 400};color:{'#4f6ef7' if _is_en else '#8b8fa3'};">EN 🇬🇧</span>
    `;
    d.body.appendChild(div);
    var cb = d.getElementById('ns-cb'), zh = d.getElementById('ns-zh'), en = d.getElementById('ns-en'), sth = d.querySelector('.nsth'), st = d.querySelector('.nst');
    function apply(isEn){{ zh.style.fontWeight=isEn?'400':'600'; zh.style.color=isEn?'#8b8fa3':'#4f6ef7'; en.style.fontWeight=isEn?'600':'400'; en.style.color=isEn?'#4f6ef7':'#8b8fa3'; sth.style.transform=isEn?'translateX(16px)':'none'; st.style.background=isEn?'#4f6ef7':'#d0d2d9'; }}
    cb.addEventListener('change',function(){{
        var lang=this.checked?'en':'zh'; apply(this.checked);
        var blob = new Blob([JSON.stringify({{updates:{{CHART_LANGUAGE:lang}}}})], {{type:'application/json'}});
        navigator.sendBeacon('http://127.0.0.1:8000/settings', blob);
        window.location.reload();
    }});
}})();
</script>
<script>
// ── 固定顶部：将 tab 栏 + topbar 改为 fixed 定位 ──
(function(){{
    var d = window.parent.document;
    var done = d.getElementById('ns-header-fixed');
    if (done) return;
    
    // 注入 CSS
    var s = d.createElement('style');
    s.id = 'ns-header-fixed';
    s.textContent = `
        #ns-top-header {{ position:fixed; top:38px; z-index:999998; background:var(--bg, #f5f6f8); border-bottom:1px solid #e4e7ed; padding:6px 16px 4px; }}
        #ns-top-header .ns-tabs {{ display:flex; gap:0; background:#e8eaef; border-radius:10px; padding:3px; }}
        #ns-top-header .ns-tab {{ border-radius:6px; padding:4px 16px; font-size:13px; font-weight:500; color:#8b8fa3; cursor:pointer; border:none; background:transparent; transition:all .15s; white-space:nowrap; }}
        #ns-top-header .ns-tab:hover {{ color:#1e2028; }}
        #ns-top-header .ns-tab.active {{ background:#fff; color:#1e2028; box-shadow:0 1px 3px rgba(0,0,0,0.04); }}
        #ns-top-header .ns-topbar {{ display:flex; justify-content:space-between; align-items:center; margin-top:6px; }}
        #ns-top-header .ns-topbar h2 {{ font-size:17px; font-weight:600; color:#1e2028; margin:0; }}
        #ns-top-header .ns-topbar p {{ font-size:12px; color:#8b8fa3; margin:1px 0 0 0; }}
        #ns-top-header .ns-badge {{ display:inline-flex; align-items:center; gap:5px; padding:3px 10px; border-radius:20px; font-size:11px; font-weight:500; }}
        #ns-top-header .ns-badge.online {{ background:#e6f7e6; color:#1a7d1a; }}
        #ns-top-header .ns-badge.offline {{ background:#fde8e8; color:#b91c1c; }}
        /* 将原生 tab 栏缩到不可见但保留点击功能 */
        .stTabs [data-baseweb="tab-list"] {{ transform:scaleY(0.001); height:0!important; min-height:0!important; padding:0!important; margin:0!important; border:0!important; overflow:visible!important; }}
        .stTabs [data-baseweb="tab-list"] [data-baseweb="tab"] {{ height:1px!important; min-height:1px!important; padding:0!important; cursor:pointer!important; pointer-events:auto!important; }}
        .stTabs [data-baseweb="tab-panel"] {{ padding-top:2px!important; }}
        /* 补偿固定头部高度 */
        section.stMain {{ padding-top:92px!important; }}
    `;
    d.head.appendChild(s);
    
    // 计算 sidebar 宽度
    function getSidebarWidth() {{
        var sb = d.querySelector('[data-testid="stSidebar"]');
        if (sb && sb.offsetWidth > 10) return sb.offsetWidth;
        // 后备：通过主内容区的 left 偏移来计算
        var main = d.querySelector('section.stMain');
        if (main) {{
            var rect = main.getBoundingClientRect();
            if (rect.left > 10) return rect.left;
        }}
        // 再后备：查找 sidebar 折叠按钮
        var btn = d.querySelector('[data-testid="stSidebarCollapseButton"], [data-testid="baseButton-header"]');
        if (btn) return btn.getBoundingClientRect().right + 10;
        return 250; // 默认
    }}
    
    // 更新固定头部位置
    function updatePosition() {{
        var h = d.getElementById('ns-top-header');
        if (!h) return;
        var sw = getSidebarWidth();
        h.style.left = sw + 'px';
        h.style.right = '0';
    }}
    
    // 读取标签名
    var tabNames = JSON.parse('{json.dumps([_("tab_chat"), _("tab_analysis"), _("tab_settings")])}');
    
    // 创建固定头部
    var header = d.createElement('div');
    header.id = 'ns-top-header';
    header.innerHTML = '<div class="ns-tabs" id="ns-fixed-tabs">' +
        tabNames.map(function(t, i) {{
            return '<button class="ns-tab' + (i===0?' active':'') + '" data-idx="'+i+'">'+t+'</button>';
        }}).join('') +
        '</div>' +
        '<div class="ns-topbar" id="ns-fixed-topbar">' +
        '<div><h2>' + tabNames[0] + '</h2><p>FlyWire 查询 · Brian2 仿真 · 架构分析</p></div>' +
        '<span class="ns-badge online">● 在线</span>' +
        '</div>';
    d.body.appendChild(header);
    updatePosition();
    
    // 点击注入的 tab → 触发原生 tab 切换
    header.querySelectorAll('.ns-tab').forEach(function(btn) {{
        btn.addEventListener('click', function() {{
            var idx = parseInt(this.getAttribute('data-idx'));
            header.querySelectorAll('.ns-tab').forEach(function(b) {{ b.classList.remove('active'); }});
            this.classList.add('active');
            // 点击原生 tab
            var nativeTabs = d.querySelectorAll('.stTabs [data-baseweb="tab"]');
            if (nativeTabs[idx]) {{
                nativeTabs[idx].click();
            }}
            // 更新 topbar 标题
            var tb = d.getElementById('ns-fixed-topbar');
            if (tb) {{
                var h2 = tb.querySelector('h2');
                if (h2) h2.textContent = tabNames[idx];
            }}
        }});
    }});
    
    // 监听 sidebar 切换
    var observer = new MutationObserver(function() {{ updatePosition(); }});
    var sb = d.querySelector('[data-testid="stSidebar"]');
    if (sb) observer.observe(sb, {{ attributes:true, attributeFilter:['style','class'] }});
    window.addEventListener('resize', updatePosition);
}})();
</script>
<script>
// ── 底部输入框：对齐侧边栏、按 tab 隐藏 ──
(function(){{
    var d = window.parent.document;
    
    function getSidebarWidth() {{
        var sb = d.querySelector('[data-testid="stSidebar"]');
        if (sb && sb.offsetWidth > 10) return sb.offsetWidth;
        return 250;
    }}
    
    function updateBottomBar() {{
        var bottom = d.querySelector('[data-testid="stBottom"]');
        if (!bottom) return;
        var sw = getSidebarWidth();
        bottom.style.left = sw + 'px';
        bottom.style.right = '0';
        bottom.style.width = 'auto';
        
        var activeTab = d.querySelector('.ns-tab.active');
        if (activeTab) {{
            var idx = parseInt(activeTab.getAttribute('data-idx'));
            bottom.style.display = (idx === 0) ? '' : 'none';
        }}
    }}
    
    updateBottomBar();
    var observer = new MutationObserver(function() {{ updateBottomBar(); }});
    var sb = d.querySelector('[data-testid="stSidebar"]');
    if (sb) observer.observe(sb, {{ attributes:true, attributeFilter:['style','class'] }});
    window.addEventListener('resize', updateBottomBar);
    
    d.addEventListener('click', function(e) {{
        var btn = e.target.closest('.ns-tab');
        if (btn) setTimeout(updateBottomBar, 50);
    }});
}})();
</script>

""", height=0, width=0)

    # ── 页面级固定底部输入框（放在 tabs 外面，确保 stBottom 固定在页面底部） ──
    inp = st.chat_input(placeholder=_("chat_input_placeholder"), key="global_chat_input")
    if inp:
        st.session_state.pending_chat_query = inp
        st.rerun()

    tab1, tab2, tab3 = st.tabs([_("tab_chat"), _("tab_analysis"), _("tab_settings")])
    with tab1: render_chat_tab()
    with tab2: render_analysis_tab()
    with tab3: render_settings_tab()

    # ── 持久化保存对话 ──
    if st.session_state.get("user"):
        save_conversations(st.session_state.user, st.session_state.conversations)

if __name__ == "__main__":
    main()
