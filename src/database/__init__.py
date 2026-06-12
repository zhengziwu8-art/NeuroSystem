"""
[⚪ 遗留] Database 包（遗留，保留参考）
重要性: ⭐
说明: 功能已被 src/retrieval/memory_store.py 替代
"""
from .db_manager import DatabaseManager, get_db_manager

__all__ = ["DatabaseManager", "get_db_manager"]
