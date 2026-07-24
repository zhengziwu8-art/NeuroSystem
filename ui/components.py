import os
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from src.utils.auth import login as auth_login, register as auth_register, logout as auth_logout
from src.utils.persistence import load_conversations, save_conversations

from ui.config import API_URL, CSS, EXAMPLES
from ui.i18n import _
from ui.state import make_conversation, get_current_conversation, update_title, rename_conversation
from ui.api_utils import (
    api_get_health,
    api_get_settings,
    api_post_query,
    api_update_settings,
    api_visualize_flywire,
)


def render_login_page():
    login_container = st.empty()
    with login_container.container():
        st.markdown(
            '<div style="max-width:400px;margin:80px auto;">',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div style="text-align:center;font-size:48px;margin-bottom:10px;">🧬</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            "<h1 style='text-align:center;font-size:24px;'>NeuroSystem</h1>",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"<p style='text-align:center;color:#8b8fa3;margin-bottom:30px;'>{_('header_subtitle')}</p>",
            unsafe_allow_html=True,
        )

        tab_log, tab_reg = st.tabs([_("login"), _("register")])
        with tab_log:
            with st.form("login_form"):
                u = st.text_input(
                    _("username"), placeholder=_("username_placeholder")
                )
                p = st.text_input(
                    _("password"), type="password", placeholder=_("password_placeholder")
                )
                if st.form_submit_button(
                    _("login"), use_container_width=True, type="primary"
                ):
                    if u and p:
                        result = auth_login(u, p)
                        if result["success"]:
                            st.session_state.user = u
                            st.session_state.session_token = result.get("token", "")
                            st.query_params["token"] = result.get("token", "")
                            st.rerun()
                        else:
                            st.error(result.get("error", _("login_failed")))
                    else:
                        st.warning(_("enter_credentials"))

        with tab_reg:
            with st.form("reg_form"):
                u2 = st.text_input(
                    _("username"), placeholder=_("new_username")
                )
                p2 = st.text_input(
                    _("password"), type="password", placeholder=_("set_password")
                )
                p2c = st.text_input(
                    _("confirm_password"),
                    type="password",
                    placeholder=_("confirm_password_placeholder"),
                )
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

        # 语言切换
        lang_cols = st.columns([1, 1])
        _cur_lang = st.session_state.get("_ui_lang", "zh")
        with lang_cols[0]:
            if st.button(
                "🇨🇳 中文",
                key="lang_zh",
                use_container_width=True,
                type="primary" if _cur_lang == "zh" else "secondary",
            ):
                if _cur_lang != "zh":
                    st.session_state._ui_lang = "zh"
                    api_update_settings({"CHART_LANGUAGE": "zh"})
                    st.rerun()
        with lang_cols[1]:
            if st.button(
                "🇬🇧 EN",
                key="lang_en",
                use_container_width=True,
                type="primary" if _cur_lang == "en" else "secondary",
            ):
                if _cur_lang != "en":
                    st.session_state._ui_lang = "en"
                    api_update_settings({"CHART_LANGUAGE": "en"})
                    st.rerun()

        if st.button(_("new_chat"), use_container_width=True, type="primary"):
            new_c = make_conversation()
            st.session_state.conversations.insert(0, new_c)
            st.session_state.current_conversation_id = new_c["id"]
            st.rerun()
        search = st.text_input(
            _("search"),
            placeholder=_("search_placeholder"),
            label_visibility="collapsed",
        )
        st.markdown(
            f'<div style="font-size:12px;color:#8b909e;margin:8px 0 4px 0;">{_("history")}</div>',
            unsafe_allow_html=True,
        )
        for conv in st.session_state.conversations:
            if search and search.lower() not in conv["title"].lower():
                continue
            active = conv["id"] == st.session_state.current_conversation_id
            prefix = "● " if active else "○ "
            if st.button(
                f"{prefix}{conv['title']}",
                key=f"conv_{conv['id']}",
                use_container_width=True,
            ):
                st.session_state.current_conversation_id = conv["id"]
                st.rerun()
        st.markdown("---")
        # 重命名 - 直接输入新名称即可
        cur = get_current_conversation()
        old = cur["title"]
        inp = st.text_input("重命名", value=old, key="rename_simple",
                             label_visibility="collapsed")
        if inp != old and inp.strip():
            rename_conversation(cur["id"], inp)
            st.rerun()
        st.markdown("---")
        # 当前对话操作
        conv = get_current_conversation()
        c1, c2 = st.columns([1, 1])
        with c1:
            if st.button(_("clear_session"), use_container_width=True, key="sidebar_clear"):
                conv["messages"] = []
                conv["title"] = _("new_conversation")
                st.rerun()
        with c2:
            payload = json.dumps(conv, ensure_ascii=False, indent=2)
            st.download_button(
                _("export_chat"),
                data=payload,
                file_name=f"chat_{conv['id'][:8]}.json",
                mime="application/json",
                use_container_width=True,
                key="sidebar_export",
            )
        if st.session_state.get("_awaiting_response", False):
            if st.button("⏹ " + _("stop_generating"), use_container_width=True, key="stop_gen"):
                st.session_state._stop_requested = True
                st.rerun()
        st.markdown("---")
        health = api_get_health()
        badge = (
            f'<span class="status-badge online">{_("backend_connected")}</span>'
            if health.get("status") == "healthy"
            else f'<span class="status-badge offline">{_("backend_disconnected")}</span>'
        )
        st.markdown(badge, unsafe_allow_html=True)


def process_query(query: str, conv: dict):
    conv["messages"].append({"role": "user", "content": query})
    update_title(conv)
    src = st.session_state.get("data_source", "auto")
    tbl = st.session_state.get("mysql_table") if src == "mysql" else None
    with st.spinner(f"{_('searching')} ({src})..."):
        result = api_post_query(query, conv["id"], source=src, mysql_table=tbl)
    conv["messages"].append(
        {
            "role": "assistant",
            "content": result.get("response", result.get("message", "")),
            "data": result.get("data", result),
            "source_label": src,
            "mysql_table": tbl if src == "mysql" else None,
        }
    )


def render_chat_tab():
    conv = get_current_conversation()
    health = api_get_health()
    status_html = (
        f'<span class="status-badge online">{_("online")}</span>'
        if health.get("status") == "healthy"
        else f'<span class="status-badge offline">{_("offline")}</span>'
    )
    st.markdown(
        f'<div class="chat-topbar"><div class="chat-topbar-start"><h2>{_("chat_title")}</h2>'
        f'<p>{_("chat_subtitle")}</p></div>{status_html}</div>',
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
            if msg["role"] == "assistant" and msg.get("source_label"):
                src = msg["source_label"]
                label_map = {"auto": _("auto"), "mysql": _("mysql"), "cave": _("cave")}
                tbl_label = ""
                if msg.get("mysql_table"):
                    tbl_label = (
                        _("table_new") if msg["mysql_table"] == "new" else _("table_old")
                    )
                st.caption(f"🔹 数据源: {label_map.get(src, src)}{tbl_label}")
            content = msg["content"]
            if content in ("__INVALID__", "__UNSUPPORTED__"):
                content = _("unsupported_query")
            elif content.startswith("__"):
                content = content.replace("__", "")
            st.markdown(content)
            render_data(msg.get("data"))

            # 消息操作按钮：复制、重试
            st.markdown('<div class="msg-actions">', unsafe_allow_html=True)
            msg_cols = st.columns([1, 8])
            with msg_cols[0]:
                if st.button("📋", key=f"copy_{id(msg)}", help=_("copy")):
                    st.session_state._copy_content = content
                    st.rerun()
            if msg["role"] == "user":
                with msg_cols[1]:
                    if st.button("🔄", key=f"retry_{id(msg)}", help=_("retry")):
                        st.session_state.pending_query = msg["content"]
                        st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

    # 处理复制到剪贴板
    if st.session_state.get("_copy_content"):
        copy_text = st.session_state._copy_content
        st.session_state._copy_content = None
        components.html(
            f'<script>navigator.clipboard.writeText({json.dumps(copy_text)});</script>',
            height=0,
            width=0,
        )
        st.toast(_("copied"), icon="📋")

    c_ds1, c_ds2, c_ds3 = st.columns([2, 2, 6])
    with c_ds1:
        src = st.radio(
            _("data_source"),
            [_("auto"), _("mysql"), _("cave")],
            index=0,
            key="src_radio",
            horizontal=True,
        )
        st.session_state.data_source = {_("auto"): "auto", _("mysql"): "mysql", _("cave"): "cave"}[
            src
        ]
    with c_ds2:
        if src == "MySQL":
            tbl = st.radio(
                "",
                [_("old_table"), _("new_table")],
                index=1,
                horizontal=True,
                label_visibility="collapsed",
            )
            st.session_state.mysql_table = {_("old_table"): "old", _("new_table"): "new"}[tbl]
            st.caption(f"📊 {tbl}")
        elif src == "CAVE":
            st.caption("🌐 FlyWire " + _("cave"))
        else:
            st.caption(_("auto_routing"))

    st.markdown("---")

    # ── 处理等待中的 AI 响应 ──
    if st.session_state.get("_awaiting_response"):
        st.session_state._awaiting_response = False
        
        last_user_msg = ""
        for m in reversed(conv["messages"]):
            if m["role"] == "user":
                last_user_msg = m["content"]
                break
        
        if last_user_msg:
            # 通过完整 Coordinator 链路处理查询（仅根据数据源路由）
            src = st.session_state.get("data_source", "auto")
            tbl = st.session_state.get("mysql_table") if src == "mysql" else None
            
            result = api_post_query(last_user_msg, conv["id"], source=src, mysql_table=tbl)
            resp = result.get("response", result.get("message", ""))
            
            with st.chat_message("assistant", avatar="🧬"):
                st.markdown(resp)
            
            st.session_state._stop_requested = False
            
            conv["messages"].append({
                "role": "assistant",
                "content": resp,
                "data": result.get("data"),
                "source_label": src,
                "mysql_table": tbl if src == "mysql" else None,
            })
            st.rerun()

    # ── 处理点击示例问题 / 重试的旧逻辑 ──
    if st.session_state.pending_query:
        pq = st.session_state.pending_query
        st.session_state.pending_query = None
        # 使用与 chat_input 相同的两阶段流程：先显示用户消息
        conv["messages"].append({"role": "user", "content": pq})
        update_title(conv)
        st.session_state._awaiting_response = True
        st.rerun()


def render_analysis_tab():
    st.markdown(
        f'<div class="chat-topbar"><div class="chat-topbar-start">'
        f'<h2>📊 {_("system_status")}</h2><p>API / Agent / 索引</p></div></div>',
        unsafe_allow_html=True,
    )
    col_left, col_right = st.columns([1, 1])
    with col_left:
        st.markdown(
            f'<div class="info-panel"><h4>{_("system_status")}</h4>',
            unsafe_allow_html=True,
        )
        health = api_get_health()
        st.markdown(
            f'<div class="info-row"><span class="label">{_("api_status")}</span>'
            f'<span class="value">{"🟢 "+_("running") if health.get("status") == "healthy" else "🔴 "+_("offline_status")}</span></div>',
            unsafe_allow_html=True,
        )
        if health.get("services"):
            agents = health["services"].get("agents", {})
            for name, info in agents.items():
                st.markdown(
                    f'<div class="info-row"><span class="label">Agent: {name}</span>'
                    f'<span class="value">{info["status"]}</span></div>',
                    unsafe_allow_html=True,
                )
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("### 🧠 FlyWire / Navis 可视化")
    st.caption("真实 CAVE/fafbseg 数据；支持 mesh、骨架、突触、镜像和多神经元电路。")
    with st.form("flywire_visualization_form"):
        root_text = st.text_input(
            "Root IDs",
            value="720575940630479697",
            help="多个 ID 使用逗号或空格分隔，最多 20 个。",
        )
        viz_c1, viz_c2, viz_c3 = st.columns(3)
        with viz_c1:
            viz_mode = st.selectbox(
                "模式", ["mesh", "skeleton", "synapses", "mirror", "circuit"]
            )
            viz_lod = st.slider("Mesh LOD", 0, 3, 2)
        with viz_c2:
            viz_materialization = st.text_input("物化版本", value="latest")
            viz_neuropils = st.text_input("Neuropils", placeholder="AL_L, AL_R")
        with viz_c3:
            viz_brain = st.checkbox("全脑背景", value=viz_mode == "mesh")
            viz_mirror = st.checkbox("额外镜像", value=False)
            viz_png = st.checkbox("导出 PNG", value=True)
        viz_submit = st.form_submit_button("生成真实可视化", type="primary")
    if viz_submit:
        import re

        try:
            root_ids = [int(value) for value in re.findall(r"\d{15,}", root_text)]
            if not root_ids:
                raise ValueError("请输入至少一个有效的 FlyWire root ID")
            materialization = (
                int(viz_materialization)
                if viz_materialization.strip().isdigit()
                else viz_materialization.strip() or "latest"
            )
            payload = {
                "root_ids": root_ids,
                "mode": viz_mode,
                "dataset": "public",
                "materialization": materialization,
                "lod": viz_lod,
                "mirror": viz_mirror,
                "include_brain": viz_brain,
                "neuropils": [value.strip() for value in viz_neuropils.split(",") if value.strip()],
                "export_html": True,
                "export_png": viz_png,
            }
            with st.spinner("正在从 FlyWire 获取真实形态并渲染…"):
                st.session_state.flywire_visualization = api_visualize_flywire(payload)
        except Exception as exc:
            st.session_state.flywire_visualization = {"status": "error", "error": str(exc)}
    viz_result = st.session_state.get("flywire_visualization")
    if viz_result:
        if viz_result.get("status") == "error":
            st.error(f"可视化失败: {viz_result.get('error')}")
        else:
            render_data(viz_result)
    st.markdown(
        f'<div class="info-panel"><h4>{_("operations")}</h4>',
        unsafe_allow_html=True,
    )
    if st.button(_("reindex_code"), use_container_width=True):
        with st.spinner(_("reindexing")):
            try:
                r = requests.post(
                    f"{API_URL}/reindex",
                    json={"rebuild_code": True},
                    timeout=300,
                )
                st.success(
                    _("reindex_done")
                    if r.status_code == 200
                    else f"{_('reindex_failed')}: {r.status_code}"
                )
            except Exception as e:
                st.error(f"{_('request_failed')}: {e}")
    st.markdown("</div>", unsafe_allow_html=True)
    with col_right:
        st.markdown(
            f'<div class="info-panel"><h4>ℹ️ {_("env_info")}</h4>',
            unsafe_allow_html=True,
        )
        st.markdown(f"**API URL**: `{API_URL}`")
        st.markdown(f"**Datastack**: `flywire_fafb_public`")
        st.markdown(f"**MySQL**: `connection`(1.05M) + `connections_no_threshold`(22.3M)")
        st.markdown(f"**User**: `{st.session_state.get('user', '-')}`")
        st.markdown(f"**Conversations**: `{len(st.session_state.get('conversations', []))}`")
        try:
            from src.retrieval.memory_store import MemoryStore
            from src.utils.config import settings as s
            mem = MemoryStore(chroma_persist_dir=s.CHROMA_PERSIST_DIR)
            st.markdown(f"**Chroma**: `{s.CHROMA_PERSIST_DIR}` ({mem.count} items)")
        except Exception:
            st.markdown("**Chroma**: `data/chroma` (unavailable)")
        st.markdown("</div>", unsafe_allow_html=True)


def render_settings_tab():
    st.markdown(
        f'<div class="chat-topbar"><div class="chat-topbar-start">'
        f'<h2>{_("settings_title")}</h2><p>{_("settings_subtitle")}</p></div></div>',
        unsafe_allow_html=True,
    )

    user = st.session_state.get("user", "?")
    st.markdown(
        f'<div class="info-panel"><h4>{_("account")}</h4>'
        f'<div class="info-row"><span class="label">{_("current_user")}</span>'
        f'<span class="value">{user}</span></div>',
        unsafe_allow_html=True,
    )
    if st.button(_("logout"), use_container_width=True):
        if st.session_state.get("session_token"):
            auth_logout(st.session_state.session_token)
        for k in [
            "user",
            "session_token",
            "conversations",
            "current_conversation_id",
            "conversations_loaded",
        ]:
            st.session_state.pop(k, None)
        st.query_params.clear()
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    cfg = api_get_settings().get("settings", {})
    st.markdown(
        f'<div class="info-panel"><h4>{_("parameters")}</h4>',
        unsafe_allow_html=True,
    )

    changed = {}
    col1, col2 = st.columns(2)
    with col1:
        timeout_val = st.number_input(
            _("query_timeout"),
            value=cfg.get("API_QUERY_TIMEOUT", 180),
            min_value=30,
            max_value=7200,
            step=30,
        )
        if timeout_val != cfg.get("API_QUERY_TIMEOUT"):
            changed["API_QUERY_TIMEOUT"] = timeout_val
        retries_val = st.number_input(
            _("max_retries"),
            value=cfg.get("COORDINATOR_MAX_RETRIES", 3),
            min_value=1,
            max_value=10,
            step=1,
        )
        if retries_val != cfg.get("COORDINATOR_MAX_RETRIES"):
            changed["COORDINATOR_MAX_RETRIES"] = retries_val
        cave_limit = st.number_input(
            _("cave_query_limit"),
            value=cfg.get("CAVE_QUERY_LIMIT", 200000),
            min_value=1000,
            max_value=1000000,
            step=10000,
        )
        if cave_limit != cfg.get("CAVE_QUERY_LIMIT"):
            changed["CAVE_QUERY_LIMIT"] = cave_limit
    with col2:
        max_rows = st.number_input(
            _("sql_max_rows"),
            value=cfg.get("SQL_MAX_ROWS", 100),
            min_value=10,
            max_value=1000,
            step=10,
        )
        if max_rows != cfg.get("SQL_MAX_ROWS"):
            changed["SQL_MAX_ROWS"] = max_rows
        cache_ttl = st.number_input(
            _("schema_cache_ttl"),
            value=cfg.get("DB_SCHEMA_CACHE_TTL", 300),
            min_value=30,
            max_value=7200,
            step=30,
        )
        if cache_ttl != cfg.get("DB_SCHEMA_CACHE_TTL"):
            changed["DB_SCHEMA_CACHE_TTL"] = cache_ttl
        temp_val = st.number_input(
            _("llm_temperature"),
            value=cfg.get("TEMPERATURE", 0.1),
            min_value=0.0,
            max_value=2.0,
            step=0.05,
            format="%.2f",
        )
        if temp_val != cfg.get("TEMPERATURE"):
            changed["TEMPERATURE"] = temp_val

    timeout_on = st.checkbox(
        _("allow_timeout"),
        value=cfg.get("ALLOW_TIMEOUT", True),
        help=(
            "开启后查询超过设定秒数将被终止；关闭后查询不限时等待"
            if st.session_state.get("_ui_lang", "zh") == "zh"
            else "When ON, queries are killed after the timeout; when OFF, no limit"
        ),
    )
    if timeout_on != cfg.get("ALLOW_TIMEOUT"):
        changed["ALLOW_TIMEOUT"] = timeout_on

    chart_lang = st.selectbox(
        _("chart_language"),
        options=["中文 (zh)", "English (en)"],
        index=0 if cfg.get("CHART_LANGUAGE", "zh") == "zh" else 1,
    )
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

    st.markdown('<div class="info-panel">', unsafe_allow_html=True)
    st.markdown(f"#### {_('env_info')}")
    st.markdown(f"**API URL**: `{API_URL}`")
    st.markdown(f"**Datastack**: `flywire_fafb_public`")
    st.markdown(
        f"**MySQL**: `connection`(1.05M) + `connections_no_threshold`(22.3M)"
    )
    st.markdown(f"**User**: `{st.session_state.get('user', '-')}`")
    st.markdown(
        f"**Conversations**: `{len(st.session_state.get('conversations', []))}`"
    )
    try:
        from src.retrieval.memory_store import MemoryStore
        from src.utils.config import settings as s

        mem = MemoryStore(chroma_persist_dir=s.CHROMA_PERSIST_DIR)
        mem_count = mem.count
        st.markdown(
            f"**Chroma**: `{s.CHROMA_PERSIST_DIR}` ({mem_count} items)"
        )
    except Exception:
        st.markdown("**Chroma**: `data/chroma` (unavailable)")
    st.markdown("</div>", unsafe_allow_html=True)


def render_data(data: dict):
    if not data:
        return
    if data.get("neuroglancer_url"):
        st.markdown(f"🔗 [{_('neuroglancer_link')}]({data['neuroglancer_url']})")
    if data.get("code"):
        with st.expander(_("code_expander"), expanded=True):
            st.code(data["code"], language="python")
            c1, c2 = st.columns([1, 1])
            with c1:
                st.download_button(
                    label="⬇️ Download .py",
                    data=data["code"],
                    file_name="brian2_simulation.py",
                    mime="text/x-python",
                    use_container_width=True,
                    key=f"dl_code_{id(data)}",
                )
            with c2:
                if data.get("filepath"):
                    st.caption(f"📁 `{Path(data['filepath']).name}`")
        # 显示仿真结果图片
        png_path = data.get("png_path", "")
        if png_path:
            png_name = Path(png_path).name
            img_url = f"{API_URL}/simulation/image/{png_name}"
            st.image(img_url, caption=_("simulation_result"), use_column_width=True)
    artifact_urls = data.get("artifact_urls") or {}
    if artifact_urls.get("html"):
        with st.expander(_("viz_3d"), expanded=True):
            components.iframe(f"{API_URL}{artifact_urls['html']}", height=650, scrolling=True)
            st.markdown(f"[⬇️ 下载 HTML]({API_URL}{artifact_urls['html']})")
    elif data.get("html_path") and os.path.exists(data["html_path"]):
        with st.expander(_("viz_3d"), expanded=True):
            with open(data["html_path"], "r", encoding="utf-8") as f:
                components.html(f.read(), height=600, scrolling=True)
    if artifact_urls.get("png"):
        st.image(f"{API_URL}{artifact_urls['png']}", caption="FlyWire / Navis static render")
        st.markdown(f"[⬇️ 下载 PNG]({API_URL}{artifact_urls['png']})")
    elif data.get("png_path") and os.path.exists(data["png_path"]):
        st.image(data["png_path"], caption="FlyWire / Navis static render")
    if data.get("data_source"):
        st.caption(
            f"数据源: {data.get('data_source')} · dataset={data.get('dataset')} · "
            f"materialization={data.get('materialization')} · demo={data.get('demo_mode', False)}"
        )
    if data.get("partners"):
        st.metric("Connections", len(data["partners"]))
