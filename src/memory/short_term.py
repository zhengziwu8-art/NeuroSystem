"""
[⚪ 遗留] 短期记忆管理（未接线，保留参考）
重要性: ⭐ (遗留代码)
调用方: 无
说明: 基于 deque 的会话级对话历史管理，已被 ChatAgent 内部列表 + MemoryStore 替代
"""
from typing import List, Optional, Dict, Any
from collections import deque
from datetime import datetime
from ..schemas.models import MemoryEntry
from ..utils.logger import logger


class ShortTermMemory:
    """短期记忆 - 当前会话的对话历史"""
    
    def __init__(self, max_length: int = 10):
        """初始化短期记忆
        
        Args:
            max_length: 最大记忆条数
        """
        self.max_length = max_length
        self.memory: deque = deque(maxlen=max_length)
    
    def add(self, query: str, response: str, context: Optional[Dict[str, Any]] = None):
        """添加记忆"""
        entry = MemoryEntry(
            query=query,
            response=response,
            timestamp=datetime.now().timestamp(),
            context=context
        )
        self.memory.append(entry)
        logger.debug(f"短期记忆添加: {query[:50]}")
    
    def get_recent(self, n: int = 5) -> List[MemoryEntry]:
        """获取最近的N条记忆"""
        return list(self.memory)[-n:]
    
    def get_context(self) -> str:
        """获取完整的对话上下文"""
        context_str = ""
        for entry in self.memory:
            context_str += f"用户: {entry.query}\n"
            context_str += f"助手: {entry.response}\n\n"
        return context_str
    
    def clear(self):
        """清空记忆"""
        self.memory.clear()
        logger.info("短期记忆已清空")
    
    def __len__(self) -> int:
        return len(self.memory)
