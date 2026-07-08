"""
[🟡 扩展] 动态规则存储与检索 — 替代硬编码规则 prompt
重要性: ⭐⭐ (提升 Agent 执行质量的关键)
调用方: BaseAgent / Coordinator
功能: 将业务规则存入 Chroma，支持按工具名语义检索
"""
from typing import List, Optional
from ..utils.logger import logger
from ..utils.config import settings


class RuleStore:
    """业务规则存储，基于 Chroma（与 memory_store 复用同一持久化目录）。

    Usage::

        store = RuleStore()
        store.store("nl2sql", "脑区匹配使用 LIKE", "rule_001")
        rules = store.retrieve("nl2sql", k=5)
    """

    def __init__(self, chroma_persist_dir: Optional[str] = None):
        self.chroma_persist_dir = chroma_persist_dir or settings.CHROMA_PERSIST_DIR
        self._collection = None

    def _get_collection(self):
        if self._collection is None:
            import chromadb
            client = chromadb.PersistentClient(path=self.chroma_persist_dir)
            try:
                self._collection = client.get_collection("task_rules")
            except Exception:
                self._collection = client.create_collection("task_rules")
        return self._collection

    def store(self, tool_name: str, rule_text: str, rule_id: str) -> None:
        """存储一条规则。

        Args:
            tool_name: 工具名（如 "nl2sql"、"flywire_query"）
            rule_text: 规则文本
            rule_id: 规则唯一 ID（如 "nl2sql_001"）
        """
        col = self._get_collection()
        # 检查是否已存在（避免重复写入）
        try:
            existing = col.get(ids=[rule_id])
            if existing and existing.get("documents") and existing["documents"][0]:
                return  # 已存在，跳过
        except Exception:
            pass

        col.add(
            documents=[rule_text],
            metadatas=[{"type": "task_rule", "tool": tool_name, "rule_id": rule_id}],
            ids=[rule_id],
        )
        logger.debug(f"规则已存储: [{tool_name}] {rule_text[:60]}...")

    def retrieve(self, tool_name: str, k: int = 10) -> List[str]:
        """检索指定工具的相关规则。

        Args:
            tool_name: 工具名
            k: 最多返回条数

        Returns:
            规则文本列表
        """
        col = self._get_collection()
        if col.count() == 0:
            return []

        # 使用 metadata 过滤 + 语义检索
        try:
            results = col.query(
                query_texts=[f"tool: {tool_name} rule"],
                n_results=k,
                where={"tool": tool_name},
            )
            return results.get("documents", [[]])[0] if results.get("documents") else []
        except Exception as e:
            logger.warning(f"规则检索失败（返回空）: {e}")
            return []

    @property
    def count(self) -> int:
        col = self._get_collection()
        return col.count() if col is not None else 0


# 全局单例
_rule_store: Optional[RuleStore] = None


def get_rule_store() -> RuleStore:
    global _rule_store
    if _rule_store is None:
        _rule_store = RuleStore()
    return _rule_store
