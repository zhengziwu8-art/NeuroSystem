API_URL = "http://127.0.0.1:8000"

EXAMPLES = [
    "connection 表有多少条记录？",
    "找出发射 GABA 的突触连接",
    "AL脑区有多少突触",
    "AL脑区的神经递质分布",
    "AL到MB脑区的神经通路有多少条",
]

BRIAN2_TEST_QUERIES = [
    "为神经元 720575940613865000 生成仿真代码",
    "仿真神经元 720575940613865000",
]

VIZ3D_TEST_QUERIES = [
    "展示神经元 720575940630479697 的真实3D mesh形态和全脑背景",
    "镜像叠加神经元 720575940630479697 的骨架",
]

CSS = """
<style>
    :root {
        --bg: #f0f2f5;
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
        --r: 12px;
        --rs: 8px;
        --shadow: 0 1px 4px rgba(0,0,0,0.06);
    }
    .stApp { background: var(--bg); }
    .main > .block-container {
        padding: 4.25rem 1.5rem 7rem !important;
        max-width: 1000px;
    }

    /* ── 侧边栏 ── */
    [data-testid="stSidebar"] {
        background: var(--side-bg);
        border-right: 1px solid var(--side-border);
        min-width: 240px !important;
    }
    [data-testid="stSidebar"] > div:first-child {
        max-height: 100vh;
        overflow-y: auto;
        padding: 0.5rem 0;
    }
    [data-testid="stSidebar"] .block-container { padding: 0 0.75rem !important; }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label { color: var(--side-text) !important; font-size: 13px; }
    [data-testid="stSidebar"] hr { border-color: var(--side-border); margin: 8px 0; }
    [data-testid="stSidebar"] .stTextInput input {
        background: #26282e;
        border: 1px solid var(--side-border);
        color: #eee;
        border-radius: var(--rs);
        font-size: 13px;
        padding: 6px 10px;
    }
    [data-testid="stSidebar"] .stTextInput input:focus {
        border-color: var(--accent);
        box-shadow: 0 0 0 2px rgba(79,110,247,0.2);
    }
    [data-testid="stSidebar"] .stButton button {
        background: transparent;
        border: none;
        color: var(--side-text);
        text-align: left;
        padding: 4px 10px;
        border-radius: var(--rs);
        font-size: 13px;
        width: 100%;
        justify-content: flex-start;
        transition: background 0.15s;
    }
    [data-testid="stSidebar"] .stButton button:hover { background: #26282e; color: #fff; }
    [data-testid="stSidebar"] .stButton button p {
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        font-size: 13px;
    }
    [data-testid="stSidebar"] button[kind="primary"] {
        background: var(--accent);
        color: #fff;
        text-align: center;
        justify-content: center;
        border: none;
        font-weight: 600;
    }
    [data-testid="stSidebar"] button[kind="primary"]:hover { background: var(--accent-hover); }
    .brand-header {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 4px 4px 10px 4px;
        border-bottom: 1px solid var(--side-border);
        margin-bottom: 8px;
    }
    .brand-icon {
        width: 28px; height: 28px;
        background: var(--accent);
        border-radius: 6px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 15px; font-weight: 700; color: #fff;
        flex-shrink: 0;
    }
    .brand-title { font-size: 14px; font-weight: 700; color: #eee; line-height: 1.2; }
    .brand-sub { font-size: 9px; color: #7a7d8f; text-transform: uppercase; letter-spacing: 0.3px; }

    /* ── 语言切换按钮 ── */
    .stTabs { padding-top: 0; }
    .stTabs [data-baseweb="tab-list"] {
        border-radius: var(--r);
        padding: 4px;
        margin-bottom: 0;
        gap: 0;
        background: #e8eaef;
    }
    .main > .block-container:has(#neurosystem-main-tabs-anchor) .stTabs [data-baseweb="tab-list"] {
        position: fixed !important;
        top: 0.65rem !important;
        left: max(260px, calc((100vw - 1000px) / 2 + 1.5rem)) !important;
        right: 1.5rem !important;
        max-width: 1000px !important;
        z-index: 9999 !important;
        box-shadow: 0 10px 28px rgba(15, 23, 42, 0.12);
        backdrop-filter: blur(12px);
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: var(--rs);
        padding: 4px 14px;
        font-size: 13px;
        font-weight: 500;
        color: var(--text2);
        transition: all 0.15s;
    }
    .stTabs [aria-selected="true"] {
        background: #fff;
        color: var(--text);
        box-shadow: var(--shadow);
    }
    .stTabs [data-baseweb="tab-panel"] { padding-top: 8px; }
    @media (max-width: 900px) {
        .main > .block-container {
            padding-top: 4.1rem !important;
        }
        .main > .block-container:has(#neurosystem-main-tabs-anchor) .stTabs [data-baseweb="tab-list"] {
            left: 1rem !important;
            right: 1rem !important;
        }
    }

    /* ── 对话顶部栏 ── */
    .chat-topbar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
    }
    .chat-topbar-start h2 { font-size: 16px; font-weight: 600; color: var(--text); margin: 0; }
    .chat-topbar-start p { font-size: 11px; color: var(--text2); margin: 0; }

    /* ── 状态徽章 ── */
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 2px 8px;
        border-radius: 20px;
        font-size: 11px;
        font-weight: 500;
    }
    .status-badge.online { background: #e6f7e6; color: #1a7d1a; }
    .status-badge.offline { background: #fde8e8; color: #b91c1c; }

    /* ── 消息气泡 ── */
    [data-testid="stChatMessage"] {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: var(--r);
        padding: 8px 14px;
        margin-bottom: 6px;
        box-shadow: var(--shadow);
    }
    [data-testid="stChatMessage"][aria-label="Chat message from user"] {
        background: #f0f3fe;
        border-color: #d5defa;
    }
    [data-testid="stChatMessage"] code {
        background: #f0f1f3;
        padding: 1px 5px;
        border-radius: 4px;
        font-size: 13px;
        color: #d63384;
    }
    [data-testid="stChatMessage"] pre {
        background: #f5f6f8 !important;
        border-radius: var(--rs);
        padding: 10px !important;
        margin: 6px 0 !important;
    }
    [data-testid="stChatMessage"] pre code {
        background: transparent !important;
        color: var(--text);
        padding: 0;
    }

    /* ── 欢迎卡片 ── */
    .welcome-card {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: var(--r);
        padding: 20px;
        text-align: center;
        margin-bottom: 12px;
    }
    .welcome-card h3 { font-size: 17px; font-weight: 600; color: var(--text); margin: 0 0 4px 0; }
    .welcome-card p { color: var(--text2); font-size: 13px; margin: 0; }

    /* ── 信息面板 ── */
    .info-panel {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: var(--r);
        padding: 12px 14px;
        margin-bottom: 10px;
    }
    .info-panel h4 { font-size: 13px; font-weight: 600; color: var(--text); margin: 0 0 6px 0; }
    .info-row {
        display: flex;
        justify-content: space-between;
        padding: 3px 0;
        font-size: 12px;
        border-bottom: 1px solid #f0f1f3;
    }
    .info-row:last-child { border-bottom: none; }
    .info-row .label { color: var(--text2); }
    .info-row .value { color: var(--text); font-weight: 500; }

    /* ── 底部固定栏 ── */
    [data-testid="stBottom"] {
        background: var(--surface);
        border-top: 1px solid var(--border);
        padding: 4px 0;
        z-index: 100;
        box-shadow: 0 -2px 10px rgba(0,0,0,0.06);
    }
    [data-testid="stBottom"] > div { max-width: 1000px; margin: 0 auto; padding: 0 1.5rem; }

    /* ── 数据源 + 模式按钮行 ── */
    [data-testid="stBottom"] .row-widget.stRadio { margin: 0; }
    [data-testid="stBottom"] .row-widget.stRadio label { font-size: 12px; }

    /* ── 聊天输入框 ── */
    .stChatInputContainer {
        border: 1px solid var(--border) !important;
        border-radius: var(--r) !important;
        background: var(--surface) !important;
    }
    .stChatInputContainer:focus-within {
        border-color: var(--accent) !important;
        box-shadow: 0 0 0 2px rgba(79,110,247,0.12) !important;
    }

    /* ── 模式按钮行 ── */
    .stButton button[kind="secondary"] {
        font-size: 12px !important;
        padding: 2px 8px !important;
        border-radius: var(--rs) !important;
    }

    /* ── 消息操作按钮（复制/重试）── */
    .msg-actions button {
        font-size: 14px !important;
        padding: 0 4px !important;
        min-width: auto !important;
        min-height: auto !important;
        line-height: 1 !important;
        background: transparent !important;
        border: none !important;
        color: var(--text3) !important;
        cursor: pointer;
    }
    .msg-actions button:hover { color: var(--text) !important; }

    /* ── 滚动条 ── */
    ::-webkit-scrollbar { width: 4px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: #d0d2d9; border-radius: 2px; }
</style>
"""
