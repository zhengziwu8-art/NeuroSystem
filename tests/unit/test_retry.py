"""
测试重试装饰器
"""
import pytest
from src.utils.retry import retry


class TemporaryError(Exception):
    """模拟临时故障"""
    pass


class PermanentError(Exception):
    """模拟永久故障"""
    pass


def test_retry_success_on_second_try():
    """第 1 次失败，第 2 次成功"""
    call_count = 0

    @retry(max_retries=2, base_delay=0.01, exceptions=(TemporaryError,))
    def unstable():
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise TemporaryError("first call failed")
        return "ok"

    assert unstable() == "ok"
    assert call_count == 2


def test_retry_exhausted():
    """重试耗尽后抛出原始异常"""
    call_count = 0

    @retry(max_retries=2, base_delay=0.01, exceptions=(TemporaryError,))
    def always_fails():
        nonlocal call_count
        call_count += 1
        raise TemporaryError("always fail")

    with pytest.raises(TemporaryError):
        always_fails()
    assert call_count == 3  # 1 次原始 + 2 次重试


def test_retry_unhandled_exception():
    """未在 exceptions 列表中的异常不触发重试"""
    call_count = 0

    @retry(max_retries=3, base_delay=0.01, exceptions=(TemporaryError,))
    def raises_value_error():
        nonlocal call_count
        call_count += 1
        raise ValueError("not handled")

    with pytest.raises(ValueError):
        raises_value_error()
    assert call_count == 1  # 只执行一次，不重试


def test_retry_success_first_try():
    """第 1 次成功，不触发重试"""

    @retry(max_retries=3, base_delay=0.01)
    def always_ok():
        return "ok"

    assert always_ok() == "ok"
