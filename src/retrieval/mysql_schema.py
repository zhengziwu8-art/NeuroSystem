"""
[🟡 扩展] MySQLSchemaIndexer — MySQL 元数据索引器
重要性: ⭐⭐ (RAG 数据库源，来自 step5，需要 MySQL 连接)
调用方: ContextBuilder, ChatAgent
调用链: ContextBuilder → MySQLSchemaIndexer → pymysql → Chroma
功能: 连接 MySQL 抓取表结构，向量化后存入 Chroma，支持 SQL 相关语义检索
"""
from typing import List, Dict, Optional

from ..utils.logger import logger


class MySQLSchemaIndexer:
    """Fetch MySQL table structures and index them into Chroma.

    Usage::

        indexer = MySQLSchemaIndexer(host="localhost", user="root", password="...", database="mydb")
        indexer.ensure_indexed()
        results = indexer.query("synapse table")   # returns list of dicts
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 3306,
        user: str = "root",
        password: str = "",
        database: str = "mydb",
        chroma_persist_dir: str = "./chroma_memory",
        collection_name: str = "database_schema",
    ):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database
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
                self._collection = None
        return self._collection

    # ------------------------------------------------------------------
    # MySQL metadata fetching
    # ------------------------------------------------------------------

    def _fetch_and_index(self):
        """Connect to MySQL, fetch all table schemas, and populate Chroma."""
        import pymysql
        client = self._get_chroma_client()

        # 仅在 force 模式下删除重建（保留已有数据避免重复索引）
        col = self._get_collection()
        if col is not None and col.count() > 0:
            client.delete_collection(self.collection_name)
        col = client.create_collection(name=self.collection_name)

        logger.info(f"连接 MySQL ({self.host}:{self.port}/{self.database}) ...")
        conn = None
        try:
            conn = pymysql.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database,
                charset='utf8mb4',
            )
        except pymysql.MySQLError:
            logger.warning("MySQL 连接失败，请检查配置。数据库元数据索引为空。")
            return

        try:
            with conn.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                tables = [row[0] for row in cursor.fetchall()]
                logger.info(f"发现 {len(tables)} 张表: {', '.join(tables)}")

                for table_name in tables:
                    cursor.execute(f"SHOW FULL COLUMNS FROM `{table_name}`")
                    columns = cursor.fetchall()

                    lines = [f"## 表: `{table_name}`\n"]
                    lines.append("| 字段名 | 类型 | 允许空 | 键 | 默认值 | 额外 | 注释 |")
                    lines.append("|--------|------|--------|-----|--------|------|------|")
                    for col_row in columns:
                        field = col_row[0]
                        col_type = col_row[1]
                        nullable = "YES" if col_row[3] == "YES" else "NO"
                        key = col_row[4] if col_row[4] else ""
                        default = str(col_row[5]) if col_row[5] is not None else "NULL"
                        extra = col_row[6] if col_row[6] else ""
                        comment = col_row[8] if col_row[8] else ""
                        lines.append(
                            f"| {field} | {col_type} | {nullable} | {key} | "
                            f"{default} | {extra} | {comment} |"
                        )
                    lines.append("")

                    desc_lines = [f"表 `{table_name}` 包含以下字段："]
                    for col_row in columns:
                        desc_lines.append(
                            f"- **{col_row[0]}** ({col_row[1]})"
                            + (f" - {col_row[8]}" if col_row[8] else "")
                        )
                    natural_text = "\n".join(desc_lines)
                    full_text = "\n".join(lines) + "\n" + natural_text

                    col.add(
                        documents=[full_text[:2000]],
                        metadatas=[{
                            "table_name": table_name,
                            "column_count": len(columns),
                            "type": "table_schema"
                        }],
                        ids=[f"mysql:{table_name}"]
                    )

                # All-tables summary
                all_tables_text = (
                    f"当前数据库 '{self.database}' 中共包含 {len(tables)} 张表："
                    f"{', '.join(tables)}"
                )
                col.add(
                    documents=[all_tables_text],
                    metadatas=[{"type": "all_tables", "table_count": len(tables)}],
                    ids=["all_tables_info"]
                )
                logger.info(f"数据库元数据索引完成，共 {len(tables)} 张表。")
        except pymysql.MySQLError as e:
            logger.error(f"MySQL 查询失败: {e}")
        finally:
            if conn:
                conn.close()

        self._collection = col

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def ensure_indexed(self, force_rebuild: bool = False):
        """Build the index if empty or force_rebuild is True."""
        col = self._get_collection()
        if col is not None and col.count() > 0 and not force_rebuild:
            logger.info(f"数据库元数据索引已存在 ({col.count()} 条), 跳过。")
            return
        self._fetch_and_index()

    def query(self, query_text: str, k: int = 3) -> List[Dict]:
        """Semantic search for relevant table schemas.

        Returns a list of dicts with keys: content, table_name, column_count, type.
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
            entry = {"content": doc, "type": meta.get("type", "")}
            if meta.get("type") == "all_tables":
                entry["table_name"] = "__all_tables__"
                entry["column_count"] = meta.get("table_count", 0)
            else:
                entry["table_name"] = meta.get("table_name", "")
                entry["column_count"] = meta.get("column_count", 0)
            snippets.append(entry)
        return snippets

    @property
    def is_indexed(self) -> bool:
        col = self._get_collection()
        return col is not None and col.count() > 0
