"""
ChatAgent - lightweight general chat agent.

The old RAG path (ContextBuilder -> MemoryStore + CodeRetriever +
MySQLSchemaIndexer) is intentionally disabled. This agent only uses the
configured system prompt, the current session history, and the LLM.
"""
from typing import Dict, Any, Optional
from pathlib import Path

from .base_agent import BaseAgent
from ..llm.client import get_llm_client
from ..utils.config import settings
from ..utils.logger import logger


class ChatAgent(BaseAgent):
    """General-purpose chat agent without vector/RAG retrieval."""

    def __init__(
        self,
        name: str = "ChatAgent",
        project_root: Optional[Path] = None,
        chroma_persist_dir: Optional[str] = None,
    ):
        super().__init__(name)
        self.project_root = project_root or Path.cwd()
        self.chroma_persist_dir = chroma_persist_dir or settings.CHROMA_PERSIST_DIR
        self._llm_client = None

    @property
    def llm_client(self):
        if self._llm_client is None:
            self._llm_client = get_llm_client()
        return self._llm_client

    def execute(self, task: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Process a general chat query using only prompt + session history."""
        logger.info("ChatAgent processing query: %s...", task[:60])

        try:
            system_content = (
                settings.SYSTEM_PROMPT
                + "\nUse only the current session history and general neuroscience knowledge. "
                + "Do not cite vector memory, code retrieval, or database schema retrieval. "
                + "If information is insufficient, state what is missing and suggest the next executable step."
            )
            system_prompt = {"role": "system", "content": system_content}
            explicit_history = [
                message for message in (context or {}).get("history_messages", [])
                if isinstance(message, dict)
                and message.get("role") in {"user", "assistant", "system"}
                and isinstance(message.get("content"), str)
            ][-12:]
            recent_history = explicit_history or self._truncate_history()
            full_messages = [system_prompt] + recent_history + [
                {"role": "user", "content": task}
            ]

            response = self.llm_client.chat(full_messages)

            self._conversation_history.append({"role": "user", "content": task})
            self._conversation_history.append({"role": "assistant", "content": response})

            return {
                "success": True,
                "response": response,
                "data": {"conversation_length": len(self._conversation_history) // 2},
            }

        except Exception as e:
            logger.error("ChatAgent execution failed: %s", e, exc_info=True)
            return {"success": False, "error": str(e), "response": f"Processing failed: {e}"}
