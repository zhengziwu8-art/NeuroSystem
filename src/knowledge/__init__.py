"""
[⚪ 遗留] Knowledge 包（遗留，保留参考）
重要性: ⭐
说明: 功能已被 src/retrieval/ 和 src/analysis/ 替代
"""
from .vector_store import VectorStore, get_vector_store

__all__ = ["VectorStore", "get_vector_store"]
