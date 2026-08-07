API_URL = "http://127.0.0.1:8000"

EXAMPLES = [
    "神经元 720575940630479697 的主要上游和下游连接伙伴分别是谁？",
    "AL_L 脑区中不同神经递质的突触分布如何，哪一种占主导？",
    "从 AL 到 MB 的直接神经通路有多少条，哪些连接最强？",
    "用交互式 3D 展示神经元 720575940630479697 的真实形态及其在全脑中的位置",
    "为神经元 720575940613865000 构建 Brian2 仿真，并生成可直接运行的代码",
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
        --bg: #f7fafc;
        --surface: #ffffff;
        --border: #dce5e8;
        --text: #172b35;
        --text2: #60737c;
        --text3: #9aabb0;
        --accent: #0f766e;
        --accent-hover: #0b625c;
        --side-bg: #114b4a;
        --side-border: #286d69;
        --side-text: #d8ebe9;
        --r: 8px;
        --rs: 8px;
        --shadow: 0 1px 4px rgba(23, 43, 52, 0.07);
    }
    .stApp { background: var(--bg); }
    .main > .block-container {
        padding: 4.25rem 1.5rem 7rem !important;
        max-width: 1000px;
    }

    /* ── 登录页 ── */
    .main > .block-container:has(#neurosystem-login-anchor) {
        max-width: none !important;
        min-height: 100vh;
        padding: 0 1.5rem !important;
        overflow: hidden;
        background: #f7fafc;
    }
    .main > .block-container:has(#neurosystem-login-anchor)::before {
        content: "";
        position: fixed;
        inset: 0 auto 0 0;
        width: 29vw;
        background: #0f5f5c;
        pointer-events: none;
    }
    .main > .block-container:has(#neurosystem-login-anchor)::after {
        content: "";
        position: fixed;
        top: 0;
        right: 0;
        width: 11vw;
        height: 22vh;
        background: #e97b5e;
        pointer-events: none;
    }
    .st-key-login_stage {
        position: relative;
        z-index: 1;
        display: flex;
        align-items: center;
        min-height: 100vh;
        width: min(1180px, 100%);
        margin: 0 auto;
        padding: 2rem 0;
    }
    .st-key-login_stage > div { width: 100%; }
    .st-key-login_panel [data-testid="stVerticalBlockBorderWrapper"] {
        background: #ffffff;
        border: 1px solid #dce5e8;
        border-radius: 8px;
        box-shadow: 0 24px 70px rgba(23, 43, 52, 0.16);
    }
    .st-key-login_panel [data-testid="stVerticalBlock"] {
        gap: 0.75rem;
    }
    .login-brand {
        text-align: center;
        padding: 0.4rem 0 0.8rem;
    }
    .login-mark {
        display: grid;
        place-items: center;
        width: 48px;
        height: 48px;
        margin: 0 auto 0.85rem;
        border-radius: 8px;
        background: #0f766e;
        color: #ffffff;
        font-size: 22px;
        font-weight: 750;
        box-shadow: 8px 8px 0 #f3b562;
    }
    .login-eyebrow {
        color: #0f766e;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0;
        margin-bottom: 0.35rem;
    }
    .login-brand h1 {
        color: #172b35;
        font-size: 28px;
        font-weight: 720;
        letter-spacing: 0;
        line-height: 1.15;
        margin: 0;
    }
    .login-brand p {
        color: #60737c;
        font-size: 13px;
        line-height: 1.55;
        margin: 0.55rem auto 0;
        max-width: 34rem;
    }
    .st-key-login_panel .stTabs [data-baseweb="tab-list"] {
        background: #eef4f4;
        border-radius: 8px;
        padding: 4px;
        margin-bottom: 0.35rem;
    }
    .st-key-login_panel .stTabs [data-baseweb="tab"] {
        min-height: 38px;
        color: #64767d;
        font-weight: 600;
    }
    .st-key-login_panel .stTabs [aria-selected="true"] {
        color: #0d625d;
        background: #ffffff;
        box-shadow: 0 1px 5px rgba(24, 71, 69, 0.10);
    }
    .st-key-login_panel .stTextInput label p {
        color: #344a53;
        font-size: 12px;
        font-weight: 600;
    }
    .st-key-login_panel [data-baseweb="input"] {
        min-height: 42px;
        border-color: #ccdadd;
        border-radius: 8px;
        background: #fbfdfd;
    }
    .st-key-login_panel [data-baseweb="input"]:focus-within {
        border-color: #0f766e;
        box-shadow: 0 0 0 3px rgba(15, 118, 110, 0.12);
    }
    .st-key-login_panel button[kind="primaryFormSubmit"] {
        min-height: 42px;
        border: 0;
        border-radius: 8px;
        background: #0f766e;
        color: #ffffff;
        font-weight: 650;
    }
    .st-key-login_panel button[kind="primaryFormSubmit"]:hover {
        background: #0b625c;
    }
    .st-key-login_panel button[kind="secondaryFormSubmit"] {
        min-height: 42px;
        border-color: #b9cccf;
        border-radius: 8px;
        color: #174b4a;
        font-weight: 650;
    }
    @media (max-width: 760px) {
        .main > .block-container:has(#neurosystem-login-anchor) {
            padding: 0 0.85rem !important;
        }
        .main > .block-container:has(#neurosystem-login-anchor)::before {
            width: 100%;
            height: 18vh;
            inset: 0 0 auto 0;
        }
        .main > .block-container:has(#neurosystem-login-anchor)::after {
            width: 24vw;
            height: 8vh;
        }
        .st-key-login_stage {
            align-items: flex-start;
            padding: 8vh 0 1.5rem;
        }
        .st-key-login_stage [data-testid="stHorizontalBlock"] {
            gap: 0;
        }
        .st-key-login_stage [data-testid="column"]:first-child,
        .st-key-login_stage [data-testid="column"]:last-child {
            display: none;
        }
        .st-key-login_stage [data-testid="column"]:nth-child(2) {
            width: 100% !important;
            flex: 1 1 100% !important;
        }
        .login-brand h1 { font-size: 25px; }
        .login-brand p { font-size: 12px; }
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
        background: #184f4d;
        border: 1px solid var(--side-border);
        color: #eee;
        border-radius: var(--rs);
        font-size: 13px;
        padding: 6px 10px;
    }
    [data-testid="stSidebar"] .stTextInput input:focus {
        border-color: var(--accent);
        box-shadow: 0 0 0 2px rgba(15, 118, 110, 0.22);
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
    [data-testid="stSidebar"] .stButton button:hover { background: #1b5a57; color: #fff; }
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
    /* 高对比度的对话导出按钮 */
    [data-testid="stSidebar"] .st-key-sidebar_export button {
        min-height: 36px;
        background: #f3b562 !important;
        border: 1px solid #d99543 !important;
        color: #263b3e !important;
        text-align: center;
        justify-content: center;
        font-weight: 700;
        box-shadow: 0 2px 6px rgba(17, 75, 74, 0.22);
    }
    [data-testid="stSidebar"] .st-key-sidebar_export button:hover {
        background: #e9a64f !important;
        border-color: #c98538 !important;
        color: #172b35 !important;
    }
    [data-testid="stSidebar"] .st-key-sidebar_export [data-testid="stDownloadButton"] button,
    [data-testid="stSidebar"] .st-key-sidebar_export [data-testid="stDownloadButton"] button:not(:hover) {
        background: #f3b562 !important;
        border: 1px solid #d99543 !important;
        color: #263b3e !important;
    }
    [data-testid="stSidebar"] .st-key-sidebar_export [data-testid="stDownloadButton"] button:hover {
        background: #e9a64f !important;
        border-color: #c98538 !important;
        color: #172b35 !important;
    }
    [data-testid="stSidebar"] .st-key-sidebar_export p,
    [data-testid="stSidebar"] .st-key-sidebar_export span {
        color: #263b3e !important;
        font-weight: 700 !important;
    }
    .backend-status {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        padding: 7px 11px;
        border-radius: 8px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0;
        border: 1px solid;
        box-shadow: 0 2px 6px rgba(17, 75, 74, 0.16);
    }
    .backend-status.online {
        background: #d8ebe9;
        border-color: #76b7b0;
        color: #0b514d !important;
    }
    .backend-status.offline {
        background: #fde2dc;
        border-color: #e79a88;
        color: #8f3527 !important;
    }
    .backend-status-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: currentColor;
        flex-shrink: 0;
    }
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
    .brand-sub { font-size: 9px; color: #9ec7c4; text-transform: uppercase; letter-spacing: 0.3px; }

    /* ── 语言切换按钮 ── */
    .stTabs { padding-top: 0; }
    .stTabs [data-baseweb="tab-list"] {
        border-radius: var(--r);
        padding: 4px;
        margin-bottom: 0;
        gap: 0;
        background: #eaf2f2;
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
        background: #edf7f6;
        border-color: #c9e5e2;
    }
    [data-testid="stChatMessage"] code {
        background: #edf3f3;
        padding: 1px 5px;
        border-radius: 4px;
        font-size: 13px;
        color: #c35f4d;
    }
    [data-testid="stChatMessage"] pre {
        background: #f2f7f7 !important;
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
        border-bottom: 1px solid #e7efef;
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
        box-shadow: 0 -2px 10px rgba(23, 43, 52, 0.08);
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
        box-shadow: 0 0 0 2px rgba(15, 118, 110, 0.12) !important;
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
    ::-webkit-scrollbar-thumb { background: #a8c5c3; border-radius: 2px; }
</style>
"""
