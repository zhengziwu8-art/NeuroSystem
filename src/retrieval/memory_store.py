"""
[🟡 扩展] MemoryStore — 长程对话记忆
重要性: ⭐⭐ (RAG 对话历史源，来自 step5)
调用方: ContextBuilder
调用链: ContextBuilder → MemoryStore → Chroma
功能: 将用户-AI 对话存入 Chroma，支持按语义检索历史讨论
"""
from datetime import datetime
from typing import List, Optional

from ..utils.logger import logger
from ..utils.retry import retry


class MemoryStore:
    """Persistent conversation memory using Chroma.

    Usage::

        store = MemoryStore(chroma_persist_dir="./chroma_memory")
        store.save("user query", "AI response")
        history = store.query("relevant past topic")   # list of text strings
    """

    def __init__(
        self,
        chroma_persist_dir: str = "./chroma_memory",
        collection_name: str = "conversation_history",
    ):
        self.chroma_persist_dir = chroma_persist_dir
        self.collection_name = collection_name
        self._chroma_client = None
        self._collection = None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_chroma_client(self):
        if self._chroma_client is None:
            import chromadb
            self._chroma_client = chromadb.PersistentClient(
                path=self.chroma_persist_dir
            )
        return self._chroma_client

    def _get_collection(self):
        if self._collection is None:
            client = self._get_chroma_client()
            try:
                self._collection = client.get_collection(self.collection_name)
            except Exception:
                self._collection = client.create_collection(self.collection_name)
        return self._collection

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @retry(max_retries=2, base_delay=0.5, exceptions=(Exception,))
    def save(self, user_input: str, ai_answer: str):
        """Store a single user-AI exchange."""
        text = f"用户: {user_input}\nAI: {ai_answer}"
        timestamp = datetime.now().isoformat()
        col = self._get_collection()
        col.add(
            documents=[text],
            metadatas=[{"timestamp": timestamp, "type": "chat"}],
            ids=[f"{timestamp}_chat"]
        )

    @retry(max_retries=2, base_delay=0.5, exceptions=(Exception,))
    def query(self, query_text: str, k: int = 3) -> List[str]:
        """Retrieve semantically relevant conversation history.

        Returns a list of text strings (user + AI pairs).
        """
        col = self._get_collection()
        if col.count() == 0:
            return []
        results = col.query(query_texts=[query_text], n_results=k)
        return results['documents'][0] if results['documents'] else []

    @property
    def count(self) -> int:
        col = self._get_collection()
        return col.count() if col is not None else 0

    def close(self) -> None:
        """Release Chroma/SQLite handles (required before deleting a store on Windows)."""
        self._collection = None
        client, self._chroma_client = self._chroma_client, None
        if client is not None:
            close = getattr(client, "close", None)
            if callable(close):
                close()

    def __enter__(self) -> "MemoryStore":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
