import os
import json
import base64
import hashlib
import queue
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

import pandas as pd
import requests
import streamlit as st

from src.utils.auth import login as auth_login, register as auth_register, logout as auth_logout
from src.utils.persistence import load_conversations, save_conversations

from ui.config import API_URL, CSS, EXAMPLES
from ui.i18n import _
from ui.state import (
    make_conversation,
    get_current_conversation,
    update_title,
    rename_conversation,
    summarize_conversation_title,
)
from ui.api_utils import (
    api_get_health,
    api_get_settings,
    api_post_query,
    api_post_query_payload,
    api_post_query_progress_payload,
    api_update_settings,
    api_visualize_flywire,
    api_visualize_flywire_payload,
    api_run_brian2,
)


def render_login_page():
    st.markdown('<span id="neurosystem-login-anchor"></span>', unsafe_allow_html=True)
    with st.container(key="login_stage"):
        left_gutter, login_column, right_gutter = st.columns([1, 1.08, 1])
        with login_column:
            with st.container(border=True, key="login_panel"):
                st.markdown(
                    '<div class="login-brand">'
                    '<div class="login-mark" aria-hidden="true">N</div>'
                    '<div class="login-eyebrow">DROSOPHILA CONNECTOME WORKSPACE</div>'
                    '<h1>NeuroSystem</h1>'
                    f'<p>{_("header_subtitle")}</p>'
                    '</div>',
                    unsafe_allow_html=True,
                )

                tab_log, tab_reg = st.tabs([_("login"), _("register")])
                with tab_log:
                    with st.form("login_form", border=False):
                        u = st.text_input(
                            _("username"),
                            placeholder=_("username_placeholder"),
                            icon=":material/person:",
                            autocomplete="username",
                        )
                        p = st.text_input(
                            _("password"),
                            type="password",
                            placeholder=_("password_placeholder"),
                            icon=":material/lock:",
                            autocomplete="current-password",
                        )
                        if st.form_submit_button(
                            _("login"),
                            width="stretch",
                            type="primary",
                            icon=":material/login:",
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
                    with st.form("reg_form", border=False):
                        u2 = st.text_input(
                            _("username"),
                            placeholder=_("new_username"),
                            icon=":material/person:",
                            autocomplete="username",
                        )
                        p2 = st.text_input(
                            _("password"),
                            type="password",
                            placeholder=_("set_password"),
                            icon=":material/lock:",
                            autocomplete="new-password",
                        )
                        p2c = st.text_input(
                            _("confirm_password"),
                            type="password",
                            placeholder=_("confirm_password_placeholder"),
                            icon=":material/verified_user:",
                            autocomplete="new-password",
                        )
                        if st.form_submit_button(
                            _("register"),
                            width="stretch",
                            icon=":material/person_add:",
                        ):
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
                width="stretch",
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
                width="stretch",
                type="primary" if _cur_lang == "en" else "secondary",
            ):
                if _cur_lang != "en":
                    st.session_state._ui_lang = "en"
                    api_update_settings({"CHART_LANGUAGE": "en"})
                    st.rerun()

        if st.button(_("new_chat"), width="stretch", type="primary"):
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
                width="stretch",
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
            if st.button(_("clear_session"), width="stretch", key="sidebar_clear"):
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
                width="stretch",
                key="sidebar_export",
                type="primary",
            )
        if st.session_state.get("_awaiting_response", False):
            if st.button("⏹ " + _("stop_generating"), width="stretch", key="stop_gen"):
                st.session_state._stop_requested = True
                st.rerun()
        st.markdown("---")
        health = api_get_health()
        badge = (
    f'<span class="backend-status online"><span class="backend-status-dot"></span>{_("backend_connected")}</span>'
    if health.get("status") == "healthy"
    else f'<span class="backend-status offline"><span class="backend-status-dot"></span>{_("backend_disconnected")}</span>'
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


def _run_with_elapsed_status(
    *,
    label: str,
    detail: str,
    active_text: str,
    success_label: str,
    error_label: str,
    worker,
    stages: dict[str, tuple[int, str]] | None = None,
):
    """Run blocking work in a worker thread while the UI shows live elapsed time.

    Streamlit UI updates must stay in the main thread. The worker callable must
    only do non-Streamlit work, e.g. an HTTP request.
    """
    result_queue: "queue.Queue[tuple[str, object]]" = queue.Queue(maxsize=1)

    progress_events: "queue.Queue[tuple[str, str]]" = queue.Queue()

    def _emit(stage: str, message: str) -> None:
        progress_events.put((stage, message))

    def _target():
        try:
            result = worker(_emit) if stages else worker()
            is_error_result = isinstance(result, dict) and (
                result.get("task_type") == "error"
                or result.get("status") == "error"
                or result.get("success") is False
            )
            result_queue.put(("error_result" if is_error_result else "ok", result))
        except Exception as exc:  # pragma: no cover - defensive UI boundary
            result_queue.put(("error", exc))

    started = time.perf_counter()
    thread = threading.Thread(target=_target, daemon=True)
    thread.start()

    status = st.status(label, expanded=True)
    current_pct = 5
    current_text = active_text
    progress = status.progress(current_pct, text=f"已运行 0.000 秒 · {current_text}")
    if detail:
        status.write(detail)

    spinner = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
    state = "error"
    payload: object = RuntimeError("后台任务没有返回结果")

    while True:
        try:
            state, payload = result_queue.get(timeout=0.05)
            break
        except queue.Empty:
            elapsed = time.perf_counter() - started
            while True:
                try:
                    stage, message = progress_events.get_nowait()
                except queue.Empty:
                    break
                if stages and stage in stages:
                    current_pct, default_text = stages[stage]
                    current_text = message or default_text
            progress.progress(
                current_pct,
                text=f"已运行 {elapsed:.3f} 秒 · {spinner[int(elapsed * 10) % len(spinner)]} {current_text}",
            )

    elapsed = time.perf_counter() - started
    failed = state != "ok"
    progress.progress(
        100,
        text=(
            f"处理失败 · 已运行 {elapsed:.3f} 秒"
            if failed else f"100% · 已运行 {elapsed:.3f} 秒 · 处理完成"
        ),
    )
    status.update(
        label=(
            f"{error_label}（已运行 {elapsed:.3f} 秒）"
            if failed else f"{success_label}（已运行 {elapsed:.3f} 秒）"
        ),
        state="error" if failed else "complete",
        expanded=failed,
    )
    return payload, elapsed, failed


def _build_query_payload_and_timeout(query: str, conv: dict, src: str, tbl: str | None):
    payload = {"query": query, "session_id": conv["id"]}
    if src and src != "auto":
        payload["source"] = src
    if tbl:
        payload["mysql_table"] = tbl

    history = [
        {"role": message.get("role"), "content": message.get("content", "")}
        for message in conv.get("messages", [])[:-1][-12:]
        if message.get("role") in {"user", "assistant"}
        and isinstance(message.get("content"), str)
    ]
    if history:
        payload["context"] = {"history_messages": history}

    cfg = api_get_settings().get("settings", {})
    allow_timeout = cfg.get("ALLOW_TIMEOUT", True)
    if not allow_timeout:
        timeout = None
    elif src == "mysql" and tbl == "new":
        timeout = None
    else:
        timeout = cfg.get("API_QUERY_TIMEOUT", 180)
    return payload, timeout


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
        selected_example = st.pills(
            "可以试试",
            EXAMPLES,
            label_visibility="collapsed",
            key="chat_examples",
        )
        if selected_example:
            st.session_state.pending_query = selected_example
            st.rerun()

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
            if msg["role"] == "assistant" and msg.get("duration_seconds") is not None:
                st.caption(f"生成耗时 {float(msg['duration_seconds']):.3f} 秒")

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
        encoded = base64.b64encode(copy_text.encode("utf-8")).decode("ascii")
        st.html(
            f'<script>navigator.clipboard.writeText(new TextDecoder().decode(Uint8Array.from(atob("{encoded}"), c => c.charCodeAt(0))));</script>',
            unsafe_allow_javascript=True,
        )
        st.toast(_("copied"), icon="📋")

    c_ds1, c_ds2, c_ds3 = st.columns([3, 2, 5])
    with c_ds1:
        source_labels = {"auto": _("auto"), "mysql": _("mysql"), "cave": _("cave")}
        current_source = st.session_state.get("data_source", "auto")
        src = st.segmented_control(
            _("data_source"),
            list(source_labels.values()),
            default=source_labels.get(current_source, _("auto")),
            key="source_selector",
        )
        st.session_state.data_source = {
            label: value for value, label in source_labels.items()
        }.get(src, "auto")
    with c_ds2:
        if st.session_state.data_source == "mysql":
            tbl = st.segmented_control(
                _("mysql"),
                [_("old_table"), _("new_table")],
                default=_("new_table"),
                label_visibility="collapsed",
            )
            st.session_state.mysql_table = {_("old_table"): "old", _("new_table"): "new"}[tbl]
            st.caption(f"📊 {tbl}")
        elif st.session_state.data_source == "cave":
            st.caption("FlyWire CAVE → Codex v783 后备")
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
            
            payload, timeout = _build_query_payload_and_timeout(
                last_user_msg, conv, src, tbl
            )
            result, elapsed, worker_failed = _run_with_elapsed_status(
                label="正在理解问题…",
                detail=f"数据策略：{src}；准备连接神经科学数据源",
                active_text="LLM 选择链路并执行 FlyWire / MySQL / Brian2 工具",
                success_label="查询与分析完成",
                error_label="处理失败",
                worker=lambda emit: api_post_query_progress_payload(payload, timeout, emit),
                stages={
                    "routing": (20, "LLM 正在选择链路"),
                    "extracting": (55, "正在提取数据或执行工具"),
                    "formatting": (82, "正在整理回答"),
                    "complete": (95, "后端处理完成"),
                },
            )
            if worker_failed and not isinstance(result, dict):
                result = {
                    "response": f"请求执行异常: {result}",
                    "task_type": "error",
                    "data": {"elapsed_seconds": elapsed},
                }
            resp = result.get("response", result.get("message", ""))
            if not resp:
                resp = "后端没有返回有效回答，请展开状态或查看系统日志。"
            failed = (
                result.get("task_type") == "error"
                or (result.get("metadata") or {}).get("status") == "error"
                or result.get("status") == "error"
            )
            
            with st.chat_message("assistant", avatar="🧬"):
                st.markdown(resp)
                render_data(result.get("data"))
            
            st.session_state._stop_requested = False
            
            conv["messages"].append({
                "role": "assistant",
                "content": resp,
                "data": result.get("data"),
                "source_label": (
                    (result.get("data") or {}).get("data_source")
                    if isinstance(result.get("data"), dict) else None
                ) or src,
                "mysql_table": tbl if src == "mysql" else None,
                "duration_seconds": round(elapsed, 3),
            })
            if not failed:
                summarize_conversation_title(conv)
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

    st.markdown("### ⚡ FlyWire / Brian2 实时数据仿真")
    st.caption(
        "模型与刺激条件由你明确选择；连接结构、突触数、递质类型和形态统计在运行时读取。"
        "FlyWire 不含膜阈值等电生理量，因此只能明确选择论文标定或完整手动参数。"
    )
    sim_model = st.segmented_control(
        "仿真模型（必选）",
        options=["lif", "adex", "izhikevich"],
        default=None,
        key="brian2_model_choice",
    )
    source_options = ["published_flywire", "manual"] if sim_model == "lif" else ["manual"]
    sim_source = st.segmented_control(
        "参数来源（必选）",
        options=source_options,
        default=None,
        key=f"brian2_source_{sim_model or 'none'}",
        format_func=lambda value: {
            "published_flywire": "果蝇 FlyWire 论文标定",
            "manual": "完整手动参数",
        }[value],
    )
    if sim_source == "published_flywire":
        st.info(
            "当前明确选择的 LIF 标定：τ=20 ms、Vrest=-52 mV、阈值=-45 mV、重置=-52 mV、"
            "不应期=2.2 ms、延迟=1.8 ms、每突触权重=0.275 mV、刺激事件权重=68.75 mV。"
        )
    if sim_model and sim_source:
        with st.form("brian2_runtime_form"):
            sim_root = st.text_input(
                "FlyWire root ID（必填）",
                value="",
                placeholder="例如 720575940596125868",
            )
            s1, s2, s3 = st.columns(3)
            with s1:
                sim_duration = st.number_input(
                    "仿真时长 (ms)", min_value=0.1, value=None, placeholder="例如 500"
                )
                sim_rate = st.number_input(
                    "Poisson 刺激频率 (Hz)", min_value=0.0, value=None, placeholder="例如 150"
                )
            with s2:
                sim_threshold = st.number_input(
                    "连接突触阈值", min_value=1, step=1, value=None, placeholder="例如 5"
                )
                sim_limit = st.number_input(
                    "每方向伙伴上限", min_value=1, max_value=200, step=1,
                    value=None, placeholder="例如 50"
                )
            with s3:
                sim_dt = st.number_input(
                    "积分步长 (ms)", min_value=0.01, value=None, placeholder="例如 0.1"
                )

            manual_parameters = {}
            if sim_source == "manual":
                st.markdown("**模型参数（所有字段必填，不自动补值）**")
                common_names = [
                    ("tau_ms", "膜时间常数 τ (ms)"),
                    ("v_rest_mv", "静息电位 (mV)"),
                    ("v_threshold_mv", "阈值电位 (mV)"),
                    ("v_reset_mv", "重置电位 (mV)"),
                    ("delay_ms", "突触延迟 (ms)"),
                    ("weight_per_synapse", "每突触权重"),
                    ("stimulus_weight", "单次刺激事件权重"),
                ]
                if sim_model in {"lif", "adex"}:
                    common_names.append(("refractory_ms", "不应期 (ms)"))
                extra_names = {
                    "lif": [],
                    "adex": [
                        ("capacitance_pf", "膜电容 (pF)"),
                        ("leak_conductance_ns", "漏电导 (nS)"),
                        ("delta_t_mv", "ΔT (mV)"),
                        ("a_ns", "适应电导 a (nS)"),
                        ("tau_w_ms", "适应时间常数 (ms)"),
                        ("b_pa", "脉冲触发适应 b (pA)"),
                    ],
                    "izhikevich": [
                        ("izh_a", "Izhikevich a"), ("izh_b", "Izhikevich b"),
                        ("izh_c", "Izhikevich c"), ("izh_d", "Izhikevich d"),
                        ("initial_v", "初始 v"),
                    ],
                }[sim_model]
                fields = common_names + extra_names
                param_columns = st.columns(3)
                for idx, (name, label) in enumerate(fields):
                    with param_columns[idx % 3]:
                        manual_parameters[name] = st.number_input(
                            label, value=None, key=f"brian2_param_{sim_model}_{name}"
                        )
            sim_submit = st.form_submit_button("运行真实数据仿真", type="primary")
        if sim_submit:
            try:
                missing_inputs = [
                    label for label, value in (
                        ("root ID", sim_root.strip()), ("仿真时长", sim_duration),
                        ("刺激频率", sim_rate), ("连接阈值", sim_threshold),
                        ("伙伴上限", sim_limit), ("积分步长", sim_dt),
                    ) if value in (None, "")
                ]
                if missing_inputs:
                    raise ValueError("请填写：" + "、".join(missing_inputs))
                if sim_source == "manual":
                    missing_parameters = [name for name, value in manual_parameters.items() if value is None]
                    if missing_parameters:
                        raise ValueError("手动参数未填写完整：" + ", ".join(missing_parameters))
                payload = {
                    "root_id": int(sim_root.strip()),
                    "model_type": sim_model,
                    "parameter_source": sim_source,
                    "duration_ms": sim_duration,
                    "stimulation_rate_hz": sim_rate,
                    "connectivity_threshold": int(sim_threshold),
                    "partner_limit": int(sim_limit),
                    "dt_ms": sim_dt,
                    "chart_language": st.session_state.get("_ui_lang", "zh"),
                    "model_parameters": manual_parameters if sim_source == "manual" else {},
                }
                with st.spinner("正在读取 FlyWire/CAVE/Codex 数据并执行 Brian2…"):
                    st.session_state.brian2_result = api_run_brian2(payload)
            except Exception as exc:
                st.session_state.brian2_result = {"success": False, "error": str(exc)}
    sim_result = st.session_state.get("brian2_result")
    if sim_result:
        if not sim_result.get("success"):
            st.error(f"Brian2 仿真失败: {sim_result.get('error')}")
        else:
            metrics = sim_result.get("metrics") or {}
            m1, m2, m3 = st.columns(3)
            m1.metric("峰电位数", metrics.get("spike_count", "-"))
            m2.metric("平均发放率", f"{metrics.get('mean_rate_hz', 0):.2f} Hz")
            m3.metric("活跃神经元", f"{metrics.get('active_neurons', 0)}/{metrics.get('neuron_count', 0)}")
            render_data(sim_result)
            with st.expander("参数与数据来源", expanded=True):
                st.json({
                    "model_parameters": sim_result.get("model_parameters"),
                    "parameter_source": sim_result.get("parameter_source"),
                    "runtime_data": sim_result.get("runtime_data"),
                })

    st.markdown("### 🧠 FlyWire / Navis 可视化")
    st.caption(
        "真实 CAVE/fafbseg 数据；CAVE 连接失败时自动使用官方 v783 预计算骨架、"
        "flat_783 mesh 与 Codex 突触坐标，不关闭 TLS 校验。"
    )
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
            if viz_mode == "synapses":
                st.caption("首次触发 Codex 回退会缓存约 317 MB 的官方 v783 坐标文件。")
            viz_lod = st.slider("Mesh LOD", 0, 3, 3)
        with viz_c2:
            viz_materialization = st.text_input("物化版本", value="latest")
            viz_neuropils = st.text_input("Neuropils", placeholder="AL_L, AL_R")
        with viz_c3:
            viz_brain = st.checkbox("全脑背景", value=viz_mode == "mesh")
            viz_mirror = st.checkbox("额外镜像", value=False)
            viz_png = st.checkbox("导出 PNG（较慢）", value=False)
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
            result, elapsed, worker_failed = _run_with_elapsed_status(
                label="正在生成交互式 3D 可视化…",
                detail="正在获取 FlyWire 形态数据，并构建可交互 Plotly/Navis 场景",
                active_text="生成 3D HTML / PNG 产物",
                success_label="3D 可视化生成完成",
                error_label="3D 可视化生成失败",
                worker=lambda: api_visualize_flywire_payload(payload),
            )
            if worker_failed and not isinstance(result, dict):
                result = {"status": "error", "error": str(result), "elapsed_seconds": elapsed}
            st.session_state.flywire_visualization = result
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
    if st.button(_("reindex_code"), width="stretch"):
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
        st.markdown("**RAG**: `disabled`（当前版本不再使用向量记忆检索）")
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
    if st.button(_("logout"), width="stretch"):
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
        if st.button(_("save_settings"), type="primary", width="stretch"):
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
    st.markdown("**RAG**: `disabled`（仅保留会话历史，不做向量检索）")
    st.markdown("</div>", unsafe_allow_html=True)


def _table_frame(value):
    """Convert common API table payloads to a DataFrame without mutating them."""
    if isinstance(value, pd.DataFrame):
        return value
    if isinstance(value, list) and value:
        if all(isinstance(row, dict) for row in value):
            return pd.DataFrame(value)
        if all(isinstance(row, (list, tuple)) for row in value):
            return pd.DataFrame(value)
    return None


def _render_result_table(title: str, value, *, key: str) -> bool:
    frame = _table_frame(value)
    if frame is None or frame.empty:
        return False
    with st.container(border=True):
        header = st.container(horizontal=True, vertical_alignment="center")
        with header:
            st.markdown(f"**{title}**")
            st.badge(f"{len(frame):,} 行", icon=":material/table_rows:", color="blue")
            st.download_button(
                "导出 CSV",
                data=frame.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"{key}.csv",
                mime="text/csv",
                icon=":material/download:",
                key=f"download_{key}",
            )
        st.dataframe(frame, hide_index=True, width="stretch", key=f"table_{key}")
    return True


def _result_key(data: dict, suffix: str) -> str:
    fingerprint = json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)
    return f"{suffix}_{hashlib.sha1(fingerprint.encode('utf-8')).hexdigest()[:10]}"


def _artifact_local_path_from_url(url: str) -> Path | None:
    """Map /visualize/artifact/name.html to the shared local artifact file."""
    if not url:
        return None
    parsed = urlparse(url)
    filename = Path(unquote(parsed.path or url)).name
    if not filename.lower().endswith((".html", ".htm")):
        return None
    candidate = Path("data") / "visualizations" / filename
    return candidate if candidate.exists() else None


def _html_embed_source(data: dict):
    """Return a source accepted by st.iframe for an already generated 3D HTML.

    Priority:
    1. Direct local html_path from /query.
    2. Local data/visualizations file inferred from artifact_urls.html.
    3. Downloaded HTML text from API artifact URL.
    4. External URL as last-resort iframe source.
    """
    html_path = data.get("html_path")
    if html_path:
        local = Path(html_path)
        if local.exists():
            return local, f"本地 HTML: {local.name}"
        candidate = Path("data") / "visualizations" / local.name
        if candidate.exists() and candidate.suffix.lower() in {".html", ".htm"}:
            return candidate, f"本地 HTML: {candidate.name}"

    artifact_html = (data.get("artifact_urls") or {}).get("html")
    if artifact_html:
        local = _artifact_local_path_from_url(str(artifact_html))
        if local is not None:
            return local, f"本地 HTML: {local.name}"

        url = str(artifact_html)
        if url.startswith("/"):
            url = f"{API_URL}{url}"
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200 and resp.text.strip():
                return resp.text, "已从后端读取 HTML 并内嵌"
        except Exception:
            pass
        return url, "使用后端 URL 内嵌"

    return None, ""


def _render_3d_html_viewer(data: dict) -> bool:
    source, source_note = _html_embed_source(data)
    if source is None:
        return False

    artifact_html = (data.get("artifact_urls") or {}).get("html")
    open_url = None
    if artifact_html:
        open_url = str(artifact_html)
        if open_url.startswith("/"):
            open_url = f"{API_URL}{open_url}"
    elif data.get("html_path"):
        local = Path(data["html_path"])
        if local.exists():
            open_url = f"{API_URL}/visualize/artifact/{local.name}"

    with st.container(border=True):
        st.subheader(f":material/view_in_ar: {_('viz_3d')}")
        st.caption("已嵌入当前对话内：拖拽旋转 · 滚轮缩放 · 双击重置视角")
        viewer_height = st.segmented_control(
            "视图高度",
            options=[520, 680, 820],
            default=680,
            format_func=lambda height: {520: "紧凑", 680: "标准", 820: "大视图"}[height],
            key=_result_key(data, "embedded_viewer_height"),
        )
        st.iframe(source, height=viewer_height or 680)
        if source_note:
            st.caption(source_note)
        if open_url:
            st.link_button(
                "内嵌异常时再新窗口打开",
                open_url,
                icon=":material/open_in_new:",
            )
    return True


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
                    width="stretch",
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
            st.image(img_url, caption=_("simulation_result"), width="stretch")
    artifact_urls = data.get("artifact_urls") or {}
    _render_3d_html_viewer(data)
    if artifact_urls.get("png"):
        st.image(f"{API_URL}{artifact_urls['png']}", caption="FlyWire / Navis static render")
        st.markdown(f"[⬇️ 下载 PNG]({API_URL}{artifact_urls['png']})")
    elif not data.get("code") and data.get("png_path") and os.path.exists(data["png_path"]):
        st.image(data["png_path"], caption="FlyWire / Navis static render")
    if data.get("data_source"):
        st.caption(
            f"数据源: {data.get('data_source')} · dataset={data.get('dataset')} · "
            f"materialization={data.get('materialization')} · snapshot={data.get('snapshot')} · "
            f"live={data.get('live', True)}"
        )
    if data.get("partners"):
        st.metric("连接记录", len(data["partners"]), border=True)
        _render_result_table(
            "连接伙伴",
            data["partners"],
            key=_result_key(data, "partners"),
        )
    rendered = {"partners"}
    for key in ("rows", "upstream", "downstream", "results", "connections", "records"):
        if key == "rows" and data.get("columns"):
            continue
        rows = data.get(key)
        if _render_result_table(
            {"rows": "查询结果", "upstream": "上游连接", "downstream": "下游连接"}.get(key, key),
            rows,
            key=_result_key(data, key),
        ):
            rendered.add(key)

    # Some SQL executors return separate columns + row arrays.
    if data.get("columns") and isinstance(data.get("rows"), list):
        try:
            sql_frame = pd.DataFrame(data["rows"], columns=data["columns"])
            _render_result_table("查询结果", sql_frame, key=_result_key(data, "sql_rows"))
            rendered.add("rows")
        except (TypeError, ValueError):
            pass

    # Surface nested table-shaped values returned by individual tools.
    for key, value in data.items():
        if key in rendered or key in {"artifact_urls", "columns", "html_path", "png_path"}:
            continue
        _render_result_table(str(key).replace("_", " "), value, key=_result_key(data, key))
