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


@patch("src.agents.coordinator.get_llm_client")
def test_self_correction_retry_on_failure(mock_get_llm, coordinator):
    """自省循环：第一次失败，第二次重试成功"""
    mock_llm = MagicMock()
    mock_llm.detect_intent.return_value = {"name": "chat", "arguments": {"message": "test"}}
    mock_get_llm.return_value = mock_llm

    with patch("src.agents.coordinator.ChatAgent.execute") as mock_execute:
        # 前 2 次返回空回复，第 3 次返回正确答案
        mock_execute.side_effect = [
            {"success": True, "response": ""},           # 第1次：空回复
            {"success": True, "response": ""},           # 第2次：空回复
            {"success": True, "response": "正确答案"},    # 第3次：满意
        ]
        result = coordinator.process_query("test")
        assert result["response"] == "正确答案"
        assert result["retry_count"] == 2  # 重试了2次
        assert mock_execute.call_count == 3


@patch("src.agents.coordinator.get_llm_client")
def test_self_correction_max_retries(mock_get_llm, coordinator):
    """自省循环：超过最大重试次数后返回最后一次结果"""
    mock_llm = MagicMock()
    mock_llm.detect_intent.return_value = {"name": "chat", "arguments": {"message": "test"}}
    mock_get_llm.return_value = mock_llm

    with patch("src.agents.coordinator.ChatAgent.execute") as mock_execute:
        mock_execute.return_value = {"success": True, "response": ""}  # 始终空回复
        result = coordinator.process_query("test")
        # 最多尝试 MAX_RETRIES 次
        assert result["retry_count"] == coordinator.MAX_RETRIES - 1
        assert mock_execute.call_count == coordinator.MAX_RETRIES


@patch("src.agents.coordinator.get_llm_client")
def test_self_correction_injects_feedback(mock_get_llm, coordinator):
    """自省循环：第二次调用时 context 中包含 _retry_feedback"""
    mock_llm = MagicMock()
    mock_llm.detect_intent.return_value = {"name": "chat", "arguments": {"message": "count"}}
    mock_get_llm.return_value = mock_llm

    with patch("src.agents.coordinator.ChatAgent.execute") as mock_execute:
        mock_execute.side_effect = [
            {"success": True, "response": "无法转换"},  # 含 NL2SQL fallback 关键词
            {"success": True, "response": "1000条"},
        ]
        result = coordinator.process_query("count")
        # 验证第二次调用时 context 中有反馈
        second_call_context = mock_execute.call_args_list[1][0][1]
        assert "_retry_feedback" in second_call_context
        assert result["response"] == "1000条"


@patch("src.agents.coordinator.get_llm_client")
def test_empty_result_triggers_retry(mock_get_llm, coordinator):
    """空结果（共 0 条记录）触发自省重试"""
    mock_llm = MagicMock()
    mock_llm.detect_intent.return_value = {"name": "nl2sql", "arguments": {"query": "test"}}
    mock_get_llm.return_value = mock_llm

    with patch("src.agents.coordinator.NeuroscienceAgent.execute") as mock_execute:
        mock_execute.side_effect = [
            {"success": True, "sql": "SELECT ...", "response": "```sql\n...\n```\n\n| id |\n| --- |\n共 0 条记录，显示 0 条"},
            {"success": True, "sql": "SELECT ...", "response": "```sql\n...\n```\n\n| id | name |\n| 1 | A |\n共 10 条记录，显示 2 条"},
        ]
        result = coordinator.process_query("test")
        assert result["response"] != "共 0 条记录"
        assert "共 10 条记录" in result["response"]
