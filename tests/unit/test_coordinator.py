"""Coordinator routing tests with all remote services mocked."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.agents.coordinator import Coordinator


@pytest.fixture
def coordinator():
    instance = Coordinator()
    instance._memory_store = MagicMock()
    instance._memory_store.query.return_value = []
    return instance


@pytest.fixture(autouse=True)
def fake_llm_client(monkeypatch):
    llm = MagicMock()
    llm.client = object()
    llm.chat.return_value = "finalized answer"
    monkeypatch.setattr("src.agents.coordinator.get_llm_client", lambda: llm)
    return llm


def test_process_query_routes_to_chat(coordinator):
    with patch("src.agents.coordinator.ChatAgent.execute") as execute:
        execute.return_value = {"success": True, "response": "hello"}
        result = coordinator.process_query("hi")
    assert result["agent_used"] == "chat"
    assert result["status"] == "success"


def test_process_query_reports_real_execution_stages(coordinator, monkeypatch):
    events = []
    monkeypatch.setattr(
        coordinator,
        "_route_with_llm",
        lambda *args, **kwargs: {"tool": "cave_query", "arguments": {}},
    )
    monkeypatch.setattr(
        coordinator,
        "_execute_route_decision",
        lambda *args, **kwargs: {"success": True, "response": "raw", "data": {}},
    )
    monkeypatch.setattr(
        coordinator,
        "_finalize_chain_response",
        lambda query, result, context: result,
    )

    result = coordinator.process_query(
        "查询神经元连接",
        progress_callback=lambda stage, message: events.append((stage, message)),
    )

    assert result["status"] == "success"
    assert [stage for stage, _ in events] == [
        "routing",
        "extracting",
        "formatting",
        "complete",
    ]
    assert "FlyWire / CAVE" in events[1][1]


def test_cave_prompt_requires_real_region_candidates_for_ambiguous_links():
    prompt = Coordinator._routing_system_prompt()

    assert "region_candidates" in prompt
    assert "禁止编造 ID" in prompt


def test_process_query_routes_to_nl2sql(coordinator):
    with patch("src.agents.coordinator.NeuroscienceAgent.execute") as execute:
        execute.return_value = {"success": True, "response": "1M"}
        result = coordinator.process_query("connection 表有多少条记录？")
    assert result["agent_used"] == "nl2sql"


def test_explicit_cave_source_wins_over_sql_keywords(coordinator):
    with patch("src.agents.coordinator.FlyWireAgent.execute") as execute:
        execute.return_value = {"success": True, "response": "CAVE result"}
        result = coordinator.process_query(
            "AL脑区有多少神经元和突触记录", source="cave"
        )
    assert result["agent_used"] == "flywire_cave"


def test_default_neuroscience_route_is_structured_cave_and_preserves_data(coordinator):
    agent = MagicMock()
    agent.execute.return_value = {
        "success": True,
        "response": "three partners",
        "data": {"data_source": "FlyWire Codex official static release", "partners": [1, 2, 3]},
    }
    coordinator._agents["flywire"] = agent
    result = coordinator.process_query("查询 720575940596125868 的下游伙伴")
    _, context = agent.execute.call_args.args
    assert context["cave_operation"]["operation"] == "connectivity"
    assert context["cave_operation"]["direction"] == "downstream"
    assert result["data"]["partners"] == [1, 2, 3]
    assert result["agent_used"] == "flywire_cave"


def test_followup_reuses_latest_root_id(coordinator):
    agent = MagicMock()
    agent.execute.return_value = {"success": True, "response": "continued", "data": {}}
    coordinator._agents["flywire"] = agent
    context = {
        "history_messages": [
            {"role": "user", "content": "查看 720575940596125868 的信息"},
            {"role": "assistant", "content": "已经找到该神经元"},
        ]
    }
    result = coordinator.process_query("它的上游呢？", context=context)
    query, agent_context = agent.execute.call_args.args
    assert "720575940596125868" in query
    assert agent_context["cave_operation"]["root_id"] == 720575940596125868
    assert agent_context["cave_operation"]["direction"] == "upstream"
    assert result["status"] == "success"


def test_common_filter_query_uses_deterministic_cave_operation(coordinator):
    agent = MagicMock()
    agent.execute.return_value = {
        "success": True,
        "response": "five neurons",
        "data": {"results": [{"root_id": 1}], "returned": 1},
    }
    coordinator._agents["flywire"] = agent

    result = coordinator.process_query(
        "查找神经递质为GABA且super_class为sensory的神经元，列出前5个",
        source="cave",
    )

    _, context = agent.execute.call_args.args
    assert context["cave_operation"] == {
        "operation": "search_neurons",
        "filters": {"nt_type": "GABA", "super_class": "sensory"},
        "limit": 5,
    }
    assert result["data"]["returned"] == 1


def test_visualization_tool_passes_all_structured_options(coordinator):
    agent = MagicMock()
    agent.execute.return_value = {"success": True, "response": "rendered"}
    args = {
        "neuron_id": 720575940630479697,
        "mode": "mirror",
        "lod": 1,
        "include_brain": True,
        "materialization": 783,
    }
    coordinator._run_agent_once(agent, "visualize_neuron", "show", {}, args)
    query, context = agent.execute.call_args.args
    assert "mirror" in query
    assert context["visualization"]["lod"] == 1
    assert context["visualization"]["include_brain"] is True
    assert context["visualization"]["root_ids"] == [720575940630479697]


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ({"success": False, "error": "down"}, "执行失败"),
        ({"success": True, "response": ""}, "回复为空"),
        ({"success": True, "response": "共 0 条记录，显示 0 条"}, "0 条记录"),
        ({"success": True, "response": "operation failed"}, "疑似包含错误"),
    ],
)
def test_unsatisfactory_result_detection(result, expected):
    assert expected in Coordinator._is_unsatisfactory(result, "query")


def test_multi_step_direct_llm_answer(coordinator):
    message = SimpleNamespace(tool_calls=None, content="direct answer")
    llm = MagicMock()
    llm.chat_with_tools.return_value = message
    with patch("src.agents.coordinator.get_llm_client", return_value=llm):
        result = coordinator.process_query("a deliberately unmatched request")
    assert result["status"] == "success"
    assert result["response"] == "direct answer"
    assert result["agent_used"] == "multi_step"


def test_multi_step_preserves_structured_tool_result_for_ui(coordinator):
    tool_call = SimpleNamespace(
        id="call-1",
        function=SimpleNamespace(
            name="cave_query",
            arguments=json.dumps({
                "operation": "search_neurons",
                "filters": {"nt_type": "GABA"},
                "limit": 5,
            }),
        ),
    )
    llm = MagicMock()
    llm.chat_with_tools.side_effect = [
        SimpleNamespace(tool_calls=[tool_call], content=None),
        SimpleNamespace(tool_calls=None, content="found five"),
    ]
    llm.chat.return_value = "final found five"
    agent = MagicMock()
    agent.execute.return_value = {
        "success": True,
        "response": "raw data",
        "data": {"returned": 5, "results": [{"root_id": 1}]},
    }
    coordinator._agents["flywire"] = agent

    with patch("src.agents.coordinator.get_llm_client", return_value=llm):
        result = coordinator.process_query("perform an advanced biological selection")

    assert result["response"] == "final found five"
    assert result["data"]["returned"] == 5
    assert result["data"]["tool_trace"][0]["tool"] == "cave_query"
    assert result["metadata"]["final_llm_applied"] is True
    llm.chat.assert_called_once()
