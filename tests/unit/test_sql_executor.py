"""
测试 SQL 执行器（使用 mock，不依赖真实 MySQL）
"""
import pytest
from unittest.mock import patch, MagicMock
from src.services.sql_executor import SQLExecutor


@pytest.fixture
def executor():
    return SQLExecutor()


def test_rejects_non_select(executor):
    """非 SELECT 语句应被拒绝"""
    result = executor.execute("DELETE FROM connection")
    assert not result["success"]
    assert "只允许执行 SELECT" in result["error"]


def test_rejects_empty_input(executor):
    """空输入应被拒绝"""
    result = executor.execute("")
    assert not result["success"]


@patch("pymysql.connect")
def test_execute_select(mock_connect, executor):
    """模拟 MySQL 返回数据（使用 DictCursor 格式）"""
    mock_cursor = MagicMock()
    mock_cursor.description = (("id",), ("name",))
    # SQLExecutor 使用 DictCursor，因此 fetchmany 返回 dict 列表
    mock_cursor.fetchmany.return_value = [{"id": 1, "name": "test"}]
    mock_cursor.rowcount = 1
    mock_conn = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_connect.return_value = mock_conn

    result = executor.execute("SELECT id, name FROM connection LIMIT 1")
    assert result["success"]
    assert result["columns"] == ["id", "name"]
    assert len(result["rows"]) == 1
    assert result["rows"][0] == [1, "test"]


@patch("pymysql.connect")
def test_format_as_text(mock_connect, executor):
    """测试格式化输出"""
    result = {
        "success": True,
        "columns": ["id", "name"],
        "rows": [[1, "test"], [2, "hello"]],
        "total": 2,
        "returned": 2,
    }
    text = executor.format_as_text(result)
    assert "id" in text
    assert "test" in text
    assert "共 2 条记录" in text


def test_format_as_text_error(executor):
    """测试错误格式化"""
    result = {"success": False, "error": "模拟错误", "rows": [], "columns": []}
    text = executor.format_as_text(result)
    assert "模拟错误" in text
