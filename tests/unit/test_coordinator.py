"""Coordinator routing tests with all remote services mocked."""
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


def test_process_query_routes_to_chat(coordinator):
    with patch("src.agents.coordinator.ChatAgent.execute") as execute:
        execute.return_value = {"success": True, "response": "hello"}
        result = coordinator.process_query("hi")
    assert result["agent_used"] == "chat"
    assert result["status"] == "success"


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
