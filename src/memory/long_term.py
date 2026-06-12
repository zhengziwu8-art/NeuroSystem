"""
[⚪ 遗留] 长期记忆管理（未接线，保留参考）
重要性: ⭐ (遗留代码)
调用方: 无
说明: 基于 SQLite 的长程记忆存储，已被 Chroma 版 MemoryStore 替代
"""
from typing import List, Optional, Dict, Any
import json
import os
from pathlib import Path
from datetime import datetime
from ..schemas.models import MemoryEntry
from ..utils.logger import logger


class LongTermMemory:
    """长期记忆 - 持久化存储"""
    
    def __init__(self, storage_path: str = "data/memory"):
        """初始化长期记忆
        
        Args:
            storage_path: 存储路径
        """
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.memory_file = self.storage_path / "long_term_memory.json"
        self.memory: List[Dict[str, Any]] = []
        self._load()
    
    def _load(self):
        """从磁盘加载记忆"""
        try:
            if self.memory_file.exists():
                with open(self.memory_file, 'r', encoding='utf-8') as f:
                    self.memory = json.load(f)
                logger.info(f"加载长期记忆: {len(self.memory)} 条")
        except Exception as e:
            logger.error(f"加载长期记忆失败: {e}")
            self.memory = []
    
    def _save(self):
        """保存记忆到磁盘"""
        try:
            with open(self.memory_file, 'w', encoding='utf-8') as f:
                json.dump(self.memory, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存长期记忆失败: {e}")
    
    def add(self, query: str, response: str, context: Optional[Dict[str, Any]] = None):
        """添加记忆"""
        entry = {
            "query": query,
            "response": response,
            "timestamp": datetime.now().isoformat(),
            "context": context
        }
        self.memory.append(entry)
        self._save()
        logger.debug(f"长期记忆添加: {query[:50]}")
    
    def search(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """搜索相关记忆"""
        results = []
        query_lower = query.lower()
        
        for entry in self.memory:
            if query_lower in entry.get("query", "").lower():
                results.append(entry)
        
        return results[:limit]
    
    def get_all(self) -> List[Dict[str, Any]]:
        """获取所有记忆"""
        return self.memory
    
    def get_recent(self, n: int = 10) -> List[Dict[str, Any]]:
        """获取最近的N条记忆"""
        return self.memory[-n:]
    
    def clear(self):
        """清空记忆"""
        self.memory = []
        self._save()
        logger.info("长期记忆已清空")
    
    def __len__(self) -> int:
        return len(self.memory)
