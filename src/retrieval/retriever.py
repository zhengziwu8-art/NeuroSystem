"""
Semantic code retriever (extracted from step5_architecture_analysis.py).

Provides CodeRetriever that manages a Chroma collection of AST-chunked project code
and supports semantic search via SentenceTransformer embeddings.
"""
from pathlib import Path
from typing import List, Dict, Optional

from ..analysis.code_indexer import build_project_index, push_chunks_to_chroma
from ..utils.logger import logger


class CodeRetriever:
    """Manage a Chroma-based code chunk index with lazy initialisation.

    Usage::

        retriever = CodeRetriever(
            project_root=Path("./my_project"),
            chroma_persist_dir="./chroma_data",
        )
        retriever.ensure_indexed()
        results = retriever.query("neuron simulation code")   # returns list of dicts
    """

    def __init__(
        self,
        project_root: Path,
        chroma_persist_dir: str = "./chroma_memory",
        collection_name: str = "project_code_ast",
        embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    ):
        self.project_root = Path(project_root)
        self.chroma_persist_dir = chroma_persist_dir
        self.collection_name = collection_name
        self._embedding_model = None
        self._embedding_model_name = embedding_model_name
        self._chroma_client = None
        self._collection = None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_embedding_model(self):
        if self._embedding_model is None:
            from sentence_transformers import SentenceTransformer
            logger.info(f"加载嵌入模型 {self._embedding_model_name} ...")
            self._embedding_model = SentenceTransformer(self._embedding_model_name)
        return self._embedding_model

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
                self._collection = None
        return self._collection

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def ensure_indexed(self, force_rebuild: bool = False):
        """Build the Chroma index if it is empty or force_rebuild is True."""
        col = self._get_collection()
        if col is not None and col.count() > 0 and not force_rebuild:
            logger.info(f"代码索引已存在 ({col.count()} 块), 跳过重建。")
            return

        logger.info("构建项目代码索引 (AST 分块) ...")
        chunks = build_project_index(self.project_root)
        client = self._get_chroma_client()

        # Clear existing collection if force-rebuilding
        if force_rebuild:
            try:
                client.delete_collection(self.collection_name)
            except Exception:
                pass

        push_chunks_to_chroma(chunks, client, collection_name=self.collection_name)
        try:
            self._collection = client.get_collection(self.collection_name)
        except Exception:
            self._collection = None
        logger.info(f"代码索引完成，共 {len(chunks)} 个代码块。")

    def query(self, query_text: str, k: int = 5) -> List[Dict]:
        """Semantic search for code chunks relevant to the query.

        Returns a list of dicts with keys:
            content, relative_path, filename, type, name, start_line, end_line
        """
        col = self._get_collection()
        if col is None or col.count() == 0:
            self.ensure_indexed()
            col = self._get_collection()

        if col is None or col.count() == 0:
            return []

        results = col.query(query_texts=[query_text], n_results=k)
        snippets = []
        for doc, meta in zip(results['documents'][0], results['metadatas'][0]):
            snippets.append({
                "content": doc,
                "relative_path": meta.get("relative_path", ""),
                "filename": meta.get("filename", ""),
                "type": meta.get("type", ""),
                "name": meta.get("name", ""),
                "start_line": int(meta.get("start_line", 0)),
                "end_line": int(meta.get("end_line", 0)),
            })
        return snippets

    @property
    def is_indexed(self) -> bool:
        col = self._get_collection()
        return col is not None and col.count() > 0

    @property
    def chunk_count(self) -> int:
        col = self._get_collection()
        return col.count() if col is not None else 0
