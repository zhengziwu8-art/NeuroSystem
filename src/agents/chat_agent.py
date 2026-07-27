"""
[🔴 核心] Chat Agent — 通用聊天 Agent（三源 RAG）
重要性: ⭐⭐⭐ (默认 fallback Agent，处理所有非 NL2SQL/FlyWire 查询)
调用方: Coordinator (src/agents/coordinator.py)
调用链: Coordinator → ChatAgent → ContextBuilder → [CodeRetriever + MySQLSchemaIndexer + MemoryStore] → LLMClient
功能: 使用 step5 的三源检索（对话记忆+代码块+数据库结构）构建 RAG 上下文，回答通用问题
"""
from typing import Dict, Any, Optional, List
from pathlib import Path

from .base_agent import BaseAgent
from ..retrieval.context_builder import ContextBuilder
from ..retrieval.mysql_schema import MySQLSchemaIndexer
from ..retrieval.rule_store import get_rule_store
from ..llm.client import get_llm_client
from ..utils.config import settings
from ..utils.logger import logger


class ChatAgent(BaseAgent):
    """General-purpose chat agent backed by 3-source RAG retrieval.

    Uses ContextBuilder to gather relevant context (conversation memory,
    project code, DB schema) and passes it to the LLM along with the query.
    """

    def __init__(
        self,
        name: str = "ChatAgent",
        project_root: Optional[Path] = None,
        chroma_persist_dir: Optional[str] = None,
    ):
        super().__init__(name)
        self.project_root = project_root or Path.cwd()
        self.chroma_persist_dir = chroma_persist_dir or settings.CHROMA_PERSIST_DIR
        self._context_builder: Optional[ContextBuilder] = None
        self._llm_client = None

    @property
    def llm_client(self):
        if self._llm_client is None:
            self._llm_client = get_llm_client()
        return self._llm_client

    @property
    def context_builder(self) -> ContextBuilder:
        if self._context_builder is None:
            # Optionally wire up DB schema indexer if MySQL is configured
            db_indexer = None
            if settings.DATABASE_URL or (settings.DB_HOST and settings.DB_NAME):
                db_indexer = MySQLSchemaIndexer(
                    host=settings.DB_HOST,
                    port=settings.DB_PORT,
                    user=settings.DB_USER,
                    password=settings.DB_PASSWORD,
                    database=settings.DB_NAME,
                    chroma_persist_dir=self.chroma_persist_dir,
                )
            self._context_builder = ContextBuilder(
                project_root=self.project_root,
                chroma_persist_dir=self.chroma_persist_dir,
                db_schema_indexer=db_indexer,
            )
        return self._context_builder

    def execute(self, task: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Process a general chat query using RAG-augmented context.

        Steps:
          1. Build 3-source context (memory, code, DB schema)
          2. Merge with conversation history
          3. Call LLM
          4. Store exchange in memory
          5. Return response
        """
        logger.info(f"ChatAgent 处理查询: {task[:60]}...")

        try:
            # 0. Inject task rules into system prompt
            system_content = settings.SYSTEM_PROMPT + (
                "\n你要直接解决用户的问题。若问题超出内置示例，仍应运用神经科学知识进行推理；"
                "需要真实 FlyWire 数值时明确建议或调用 CAVE 工具，不得编造数据。"
                "结合本次会话历史理解省略、指代和追问。"
            )
            try:
                rules = get_rule_store().retrieve("chat", k=5)
                if rules:
                    rules_text = "\n".join(f"- {r}" for r in rules)
                    system_content += f"\n\n【任务规则】\n{rules_text}"
            except Exception as e:
                logger.warning(f"规则检索失败: {e}")

            # 1. Build RAG context
            extra_context = self.context_builder.build(task)

            # 2. Merge messages (使用基类的 _truncate_history 进行 token 预算控制)
            system_prompt = {"role": "system", "content": system_content}
            explicit_history = [
                message for message in (context or {}).get("history_messages", [])
                if isinstance(message, dict)
                and message.get("role") in {"user", "assistant", "system"}
                and isinstance(message.get("content"), str)
            ][-12:]
            recent_history = explicit_history or self._truncate_history()
            full_messages = [system_prompt] + extra_context + recent_history + [
                {"role": "user", "content": task}
            ]

            # 3. Call LLM
            response = self.llm_client.chat(full_messages)

            # 4. Store in memory
            self.context_builder.memory_store.save(task, response)
            self._conversation_history.append({"role": "user", "content": task})
            self._conversation_history.append({"role": "assistant", "content": response})

            return {
                "success": True,
                "response": response,
                "data": {"conversation_length": len(self._conversation_history) // 2},
            }

        except Exception as e:
            logger.error(f"ChatAgent 执行失败: {e}", exc_info=True)
            return {"success": False, "error": str(e), "response": f"处理失败: {e}"}
