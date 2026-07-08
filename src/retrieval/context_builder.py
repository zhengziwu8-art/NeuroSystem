"""
[🔴 核心] ContextBuilder — 三源 RAG 上下文构建器
重要性: ⭐⭐⭐ (RAG 核心引擎，来自 step5)
调用方: ChatAgent
调用链: ChatAgent → ContextBuilder → [MemoryStore + CodeRetriever + MySQLSchemaIndexer]
功能: 协调对话记忆/代码块/数据库结构三路检索，构建防幻觉增强系统提示
"""
from typing import List, Dict, Optional
from pathlib import Path

from .memory_store import MemoryStore
from .retriever import CodeRetriever
from .mysql_schema import MySQLSchemaIndexer

from ..utils.logger import logger


# Default keywords that trigger DB schema retrieval
DB_KEYWORDS = [
    "SQL", "查询", "数据表", "表结构", "字段", "连接", "MySQL",
    "数据库", "SELECT", "INSERT", "UPDATE", "DELETE", "JOIN", "建表",
]

# Default keywords that trigger architecture report generation
ARCHITECTURE_KEYWORDS = [
    "架构", "结构", "设计", "依赖", "重构", "改进建议",
    "分析项目", "循环依赖", "模块划分",
]


class ContextBuilder:
    """Build enriched system context for LLM queries via 3-source retrieval.

    Usage::

        builder = ContextBuilder(project_root=Path("./my_project"))
        context_messages = builder.build("what is the project structure?")
        # returns a list of {"role": "system", "content": "..."} messages
    """

    def __init__(
        self,
        project_root: Path,
        chroma_persist_dir: Optional[str] = None,
        db_schema_indexer: Optional[MySQLSchemaIndexer] = None,
        max_code_chunk_chars: int = 800,
    ):
        self.project_root = Path(project_root)
        if chroma_persist_dir is None:
            from ..utils.config import settings
            chroma_persist_dir = settings.CHROMA_PERSIST_DIR
        self.chroma_persist_dir = chroma_persist_dir
        self.db_schema_indexer = db_schema_indexer
        self.max_code_chunk_chars = max_code_chunk_chars

        self._memory_store: Optional[MemoryStore] = None
        self._code_retriever: Optional[CodeRetriever] = None

    # ------------------------------------------------------------------
    # Lazy sub-service initialisation
    # ------------------------------------------------------------------

    @property
    def memory_store(self) -> MemoryStore:
        if self._memory_store is None:
            self._memory_store = MemoryStore(
                chroma_persist_dir=self.chroma_persist_dir
            )
        return self._memory_store

    @property
    def code_retriever(self) -> CodeRetriever:
        if self._code_retriever is None:
            self._code_retriever = CodeRetriever(
                project_root=self.project_root,
                chroma_persist_dir=self.chroma_persist_dir,
            )
        return self._code_retriever

    # ------------------------------------------------------------------
    # Token budget accounting (crude estimate)
    # ------------------------------------------------------------------

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """Very rough token estimation (~4 chars per token for mixed text)."""
        return len(text) // 4

    @staticmethod
    def _truncate_by_budget(
        messages: List[Dict], max_token_budget: int
    ) -> List[Dict]:
        """Drop earliest messages to stay within budget (keeps last user msg)."""
        if not messages:
            return messages
        total = sum(
            ContextBuilder._estimate_tokens(m.get("content", ""))
            for m in messages
        )
        if total <= max_token_budget:
            return messages

        budget = max_token_budget
        result: List[Dict] = []
        for m in reversed(messages):
            tokens = ContextBuilder._estimate_tokens(m.get("content", ""))
            if budget - tokens >= 0 or not result:
                result.insert(0, m)
                budget -= tokens
            else:
                break
        # Force-truncate content of the last message if still over budget
        if result:
            last = result[-1]
            max_chars = max_token_budget * 4 // 2
            if len(last.get("content", "")) > max_chars:
                last["content"] = (
                    last["content"][:max_chars]
                    + "\n\n# ... [截断：上下文过长]"
                )
        return result

    # ------------------------------------------------------------------
    # Main build method
    # ------------------------------------------------------------------

    def build(
        self,
        user_input: str,
        max_context_tokens: int = 6000,
    ) -> List[Dict[str, str]]:
        """Build augmented system-context messages from 3 sources.

        Returns a list of ``{"role": "system", "content": "..."}`` dicts.
        """
        context_messages: List[Dict[str, str]] = []

        # 1. Conversation memory
        memory_snippets = self.memory_store.query(user_input)
        if memory_snippets:
            memory_text = "【与当前问题相关的历史讨论】\n" + "\n---\n".join(memory_snippets)
            context_messages.append({"role": "system", "content": memory_text})

        # 2. Project code chunks
        code_blocks = self.code_retriever.query(user_input)
        if code_blocks:
            parts = []
            for block in code_blocks:
                content = block['content']
                if len(content) > self.max_code_chunk_chars:
                    content = content[:self.max_code_chunk_chars] + "\n    # ... [截断]"
                parts.append(
                    f"### {block['type']} `{block['name']}`\n"
                    f"**文件**: `{block['relative_path']}` "
                    f"(行 {block['start_line']}-{block['end_line']})\n"
                    f"```python\n{content}\n```"
                )
            code_text = "【相关项目代码片段】\n\n" + "\n\n".join(parts)
            context_messages.append({"role": "system", "content": code_text})

        # 3. DB schema (keyword-triggered)
        if any(kw.lower() in user_input.lower() for kw in DB_KEYWORDS):
            if self.db_schema_indexer:
                schema_snippets = self.db_schema_indexer.query(user_input)
                if schema_snippets:
                    schema_parts = []
                    for snip in schema_snippets:
                        if snip.get("type") == "all_tables":
                            schema_parts.append(
                                f"### 📋 全表列表\n{snip['content']}"
                            )
                        else:
                            schema_parts.append(
                                f"### 表: `{snip['table_name']}` "
                                f"({snip['column_count']} 个字段)\n{snip['content']}"
                            )
                    schema_text = "【相关数据库表结构】\n\n" + "\n\n".join(schema_parts)
                    context_messages.append({"role": "system", "content": schema_text})

                    # SQL generation instruction
                    context_messages.append({
                        "role": "system",
                        "content": (
                            "请基于上述【数据库表结构】，生成准确的 MySQL 查询语句。"
                            "确保：\n"
                            "- 字段名和表名与上述结构完全一致\n"
                            "- 使用合理的 JOIN 条件\n"
                            "- 添加必要的注释\n"
                            "- 如果用户需求不明确，请先列出需要确认的假设"
                        )
                    })

        # 4. Anti-hallucination instruction
        context_messages.append({
            "role": "system",
            "content": (
                "请根据提供的对话历史、代码片段和数据库结构回答用户的问题。"
                "如果引用了代码，请注明来源文件路径。如果不确定，请如实说明。"
            )
        })

        return self._truncate_by_budget(context_messages, max_context_tokens)

    # ------------------------------------------------------------------
    # Convenience
    # ------------------------------------------------------------------

    def ensure_indexed(self):
        """Pre-warm all indexes (call once at startup)."""
        self.code_retriever.ensure_indexed()
        if self.db_schema_indexer:
            self.db_schema_indexer.ensure_indexed()
