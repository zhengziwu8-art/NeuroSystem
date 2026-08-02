import json
import requests
import streamlit as st

from ui.config import API_URL
from ui.i18n import _


@st.cache_data(ttl=3, max_entries=4, show_spinner=False)
def api_get_health() -> dict:
    try:
        r = requests.get(f"{API_URL}/health", timeout=3)
        return r.json() if r.status_code == 200 else {"status": "error"}
    except Exception:
        return {"status": "unreachable"}


@st.cache_data(ttl=10, max_entries=4, show_spinner=False)
def api_get_settings() -> dict:
    try:
        r = requests.get(f"{API_URL}/settings", timeout=5)
        return r.json() if r.status_code == 200 else {"settings": {}}
    except Exception:
        return {"settings": {}}


def api_update_settings(updates: dict) -> dict:
    try:
        r = requests.post(
            f"{API_URL}/settings", json={"updates": updates}, timeout=10
        )
        result = r.json() if r.status_code == 200 else {"status": "error"}
        api_get_settings.clear()
        return result
    except Exception as e:
        return {"status": "error", "detail": str(e)}


def api_visualize_flywire(payload: dict) -> dict:
    """Create real FlyWire/Navis visualization artifacts."""
    return api_visualize_flywire_payload(payload)


def api_visualize_flywire_payload(payload: dict) -> dict:
    """Thread-safe FlyWire visualization request helper.

    This variant avoids Streamlit state/cache access so the UI can call it from
    a background worker while the main thread refreshes an elapsed-time display.
    """
    try:
        r = requests.post(f"{API_URL}/visualize/flywire", json=payload, timeout=600)
        if r.status_code == 200:
            return r.json()
        try:
            detail = r.json().get("detail", r.text)
        except Exception:
            detail = r.text
        return {"status": "error", "error": detail}
    except requests.exceptions.ConnectionError:
        return {"status": "error", "error": "无法连接后端服务"}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def api_run_brian2(payload: dict) -> dict:
    """Run a fully specified FlyWire/Brian2 simulation."""
    try:
        r = requests.post(f"{API_URL}/simulation/run", json=payload, timeout=600)
        if r.status_code == 200:
            return r.json()
        try:
            detail = r.json().get("detail", r.text)
        except Exception:
            detail = r.text
        return {"success": False, "error": detail}
    except requests.exceptions.ConnectionError:
        return {"success": False, "error": _("cannot_connect")}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def api_post_query(
    query: str,
    session_id: str,
    source: str = None,
    mysql_table: str = None,
    history: list[dict] | None = None,
) -> dict:
    try:
        payload = {"query": query, "session_id": session_id}
        if source and source != "auto":
            payload["source"] = source
        if mysql_table:
            payload["mysql_table"] = mysql_table
        if history:
            payload["context"] = {
                "history_messages": [
                    {"role": message.get("role"), "content": message.get("content", "")}
                    for message in history[-12:]
                    if message.get("role") in {"user", "assistant"}
                    and isinstance(message.get("content"), str)
                ]
            }

        cfg = api_get_settings().get("settings", {})
        allow_timeout = cfg.get("ALLOW_TIMEOUT", True)
        if not allow_timeout:
            actual_timeout = None
        elif source == "mysql" and mysql_table == "new":
            actual_timeout = None
        else:
            actual_timeout = cfg.get("API_QUERY_TIMEOUT", 180)

        return api_post_query_payload(payload, actual_timeout)
    except requests.exceptions.ConnectionError:
        return {"response": _("cannot_connect"), "task_type": "error"}
    except Exception as e:
        return {"response": f"{_('request_failed')}: {e}", "task_type": "error"}


def api_post_query_payload(payload: dict, timeout=None) -> dict:
    """Thread-safe /query request helper.

    The regular ``api_post_query`` reads Streamlit settings and translations.
    This helper only performs the HTTP request, which lets the caller compute
    settings in the main Streamlit thread and run the network call in a worker.
    """
    try:
        r = requests.post(f"{API_URL}/query", json=payload, timeout=timeout)
        if r.status_code == 200:
            return r.json()
        return {
            "response": f"后端服务返回错误 ({r.status_code})",
            "task_type": "error",
        }
    except requests.exceptions.ConnectionError:
        return {"response": "无法连接后端服务", "task_type": "error"}
    except Exception as e:
        return {"response": f"请求失败: {e}", "task_type": "error"}


def api_post_query_progress_payload(payload: dict, timeout, progress_callback) -> dict:
    """Execute a query through SSE and forward real backend stage events."""
    try:
        with requests.post(
            f"{API_URL}/query/stream",
            json=payload,
            stream=True,
            timeout=(5, timeout),
        ) as response:
            if response.status_code != 200:
                return {
                    "response": f"后端服务返回错误 ({response.status_code})",
                    "task_type": "error",
                }
            for line in response.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                try:
                    event = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue
                if event.get("type") == "progress":
                    progress_callback(event.get("stage", "working"), event.get("content", ""))
                elif event.get("type") == "error":
                    return {"response": event.get("content", "查询失败"), "task_type": "error"}
                elif event.get("type") == "done":
                    return {
                        "response": event.get("full_content", ""),
                        "task_type": event.get("task_type", "general"),
                        "status": event.get("status", "success"),
                        "data": event.get("data"),
                        "metadata": event.get("metadata") or {},
                    }
        return {"response": "后端未返回完成事件", "task_type": "error"}
    except requests.exceptions.ConnectionError:
        return {"response": "无法连接后端服务", "task_type": "error"}
    except Exception as exc:
        return {"response": f"请求失败: {exc}", "task_type": "error"}





def api_post_query_stream(query: str, session_id: str):
    """流式查询 — 逐 token 产出 SSE 事件字典"""
    try:
        payload = {"query": query, "session_id": session_id}
        payload["mode"] = st.session_state.get("query_mode", "auto")
        src = st.session_state.get("data_source", "auto")
        if src != "auto":
            payload["source"] = src
        if src == "mysql":
            payload["mysql_table"] = st.session_state.get("mysql_table", "new")

        with requests.post(
            f"{API_URL}/query/stream",
            json=payload,
            stream=True,
            timeout=180,
        ) as r:
            if r.status_code != 200:
                yield {"type": "error", "content": f"HTTP {r.status_code}"}
                return
            # 逐行读取 SSE，实现实时流式
            for line in r.iter_lines(decode_unicode=True):
                if not line:
                    continue
                if line.startswith("data: "):
                    try:
                        yield json.loads(line[6:])
                    except json.JSONDecodeError:
                        pass
    except requests.exceptions.ConnectionError:
        yield {"type": "error", "content": _("cannot_connect")}
    except Exception as e:
        yield {"type": "error", "content": str(e)}
