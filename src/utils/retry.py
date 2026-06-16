"""
[🟢 工具] 重试装饰器 — 为外部依赖调用添加指数退避重试
重要性: ⭐ (辅助工具)
调用方: LLMClient, SQLExecutor, MemoryStore 等
功能: 提供统一的指数退避重试机制，支持超时和异常过滤
"""
import functools
import time
import logging
from typing import Type, Tuple, Optional, Callable

logger = logging.getLogger(__name__)


def retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    timeout: Optional[float] = None,
):
    """指数退避重试装饰器。

    Args:
        max_retries: 最大重试次数
        base_delay: 初始延迟（秒），每次重试翻倍
        max_delay: 最大延迟（秒）
        exceptions: 需要重试的异常类型元组
        timeout: 单次调用的超时时间（秒），None 表示不超时

    Usage::

        @retry(max_retries=3, exceptions=(ConnectionError, TimeoutError))
        def unstable_network_call():
            ...
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exc = None
            delay = base_delay

            for attempt in range(1, max_retries + 2):  # +1 表示首次尝试
                try:
                    if timeout is not None:
                        import signal
                        # 注意：signal 超时仅在 Unix 上完全可靠
                        # 这里用计时 + 手动检查作为简单跨平台方案
                        start = time.monotonic()
                        result = func(*args, **kwargs)
                        elapsed = time.monotonic() - start
                        if elapsed > timeout:
                            raise TimeoutError(
                                f"调用超时（{elapsed:.1f}s > {timeout}s）"
                            )
                        return result
                    else:
                        return func(*args, **kwargs)

                except exceptions as e:
                    last_exc = e
                    if attempt <= max_retries:
                        logger.warning(
                            f"{func.__name__} 第 {attempt}/{max_retries} 次重试: {e}"
                        )
                        time.sleep(delay)
                        delay = min(delay * 2, max_delay)
                    else:
                        logger.error(
                            f"{func.__name__} 重试 {max_retries} 次后仍失败: {e}"
                        )
                        raise

            # 所有重试均失败
            raise last_exc  # type: ignore[misc]

        return wrapper

    return decorator
