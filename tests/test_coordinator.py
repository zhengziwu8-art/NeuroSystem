"""
测试 Coordinator（使用 mock 避免真实 LLM 调用）
"""
import pytest
from unittest.mock import patch, MagicMock
from src.agents.coordinator import Coordinator


@pytest.fixture
def coordinator():
    return Coordinator()


@patch("src.agents.coordinator.get_llm_client")
def test_process_query_routes_to_chat(mock_get_llm, coordinator):
    """当 LLM 无法识别意图时，回退到 chat"""
    mock_llm = MagicMock()
    mock_llm.detect_intent.return_value = {"name": "chat", "arguments": {"message": "hi"}}
    mock_get_llm.return_value = mock_llm

    with patch("src.agents.coordinator.ChatAgent.execute") as mock_execute:
        mock_execute.return_value = {"success": True, "response": "hello"}
        result = coordinator.process_query("hi")
        assert result["agent_used"] == "chat"
        assert result["success"]


@patch("src.agents.coordinator.get_llm_client")
def test_process_query_routes_to_nl2sql(mock_get_llm, coordinator):
    """LLM 选择 nl2sql 工具时应路由到 NeuroscienceAgent"""
    mock_llm = MagicMock()
    mock_llm.detect_intent.return_value = {
        "name": "nl2sql",
        "arguments": {"query": "connection 表有多少条记录？"}
    }
    mock_get_llm.return_value = mock_llm

    with patch("src.agents.coordinator.NeuroscienceAgent.execute") as mock_execute:
        mock_execute.return_value = {"success": True, "sql": "SELECT COUNT(*) FROM connection", "response": "1M"}
        result = coordinator.process_query("connection 表有多少条记录？")
        assert result["agent_used"] == "nl2sql"


@patch("src.agents.coordinator.get_llm_client")
def test_process_query_llm_error_fallback(mock_get_llm, coordinator):
    """LLM 检测异常时回退到 chat"""
    mock_llm = MagicMock()
    mock_llm.detect_intent.side_effect = Exception("API 错误")
    mock_get_llm.return_value = mock_llm

    result = coordinator.process_query("test")
    assert result["status"] == "error"
    assert "API 错误" in result["response"]
