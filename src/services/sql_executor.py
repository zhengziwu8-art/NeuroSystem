"""
[🟡 扩展] SQL 执行器 — 执行生成的 SQL 并返回格式化结果
重要性: ⭐⭐ (核心链路必需)
调用方: NeuroscienceAgent
功能: 接收 SELECT 语句 → 连接 MySQL 执行 → 返回表格文本/JSON
"""
import pymysql
from typing import List, Dict, Any, Optional
from ..utils.config import settings
from ..utils.logger import logger
from ..utils.retry import retry


import threading

class SQLExecutor:
    """MySQL SQL 执行器，只允许执行 SELECT 查询（每查询新建连接，线程安全）"""

    def __init__(self):
        pass

    def _connect(self) -> pymysql.Connection:
        """每次调用创建新连接，避免线程安全问题"""
        return pymysql.connect(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME,
            charset="utf8mb4",
            connect_timeout=5,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
        )

    @retry(max_retries=2, base_delay=1.0, exceptions=(pymysql.MySQLError, ConnectionError))
    def execute(self, sql: str, max_rows: int = 100, query_timeout: int = 60) -> Dict[str, Any]:
        """执行 SELECT 语句，返回格式化的结果。

        Args:
            sql: 要执行的 SQL 语句
            max_rows: 最大返回行数
            query_timeout: 查询超时秒数（默认 30s，超时则终止查询）
        """
        sql_stripped = sql.strip().upper()
        if not sql_stripped.startswith("SELECT"):
            return {"success": False, "error": "只允许执行 SELECT 语句", "rows": [], "columns": []}

        # 安全防护 1：禁止多语句注入
        if ";" in sql_stripped.rstrip(";"):
            return {"success": False, "error": "不支持多语句执行", "rows": [], "columns": []}

        # 安全防护 2：禁止写操作关键字（排除字符串常量中的内容，防 LLM 幻觉生成危险 SQL）
        import re
        # 移除单引号内的字符串常量后再检查
        sql_no_strings = re.sub(r"'[^']*'", "''", sql)
        dangerous_pattern = re.compile(
            r'\b(INSERT|UPDATE|DELETE\s+FROM|DROP\s+(TABLE|DATABASE)|ALTER\s+(TABLE|DATABASE)|CREATE\s+(TABLE|DATABASE)|TRUNCATE|REPLACE|LOAD|GRANT|REVOKE)\b',
            re.IGNORECASE
        )
        if dangerous_pattern.search(sql_no_strings):
            return {"success": False, "error": "疑似危险 SQL：包含非查询关键字", "rows": [], "columns": []}

        conn = None
        try:
            conn = self._connect()
            with conn.cursor() as cursor:
                # 设置 MySQL 查询超时（毫秒），COUNT(*) 等大表查询需要更长时间
                cursor.execute(f"SET SESSION max_execution_time = {query_timeout * 1000}")
                cursor.execute(sql)
                rows = cursor.fetchmany(max_rows)
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                returned = len(rows)
                total = cursor.rowcount
                # 注意：MySQL 的 SELECT 语句 cursor.rowcount 总是 -1
                # 因此 total = returned 不代表真实总数，仅当 returned < max_rows 才确认是全部
                if total == -1 or total < returned:
                    total = returned  # 保守：至少返回了这么多

            return {
                "success": True,
                "columns": columns,
                "rows": [list(row.values()) for row in rows],
                "total": total,
                "returned": returned,
            }
        except pymysql.MySQLError as e:
            error_msg = str(e)
            # 超时错误友好提示
            if "timeout" in error_msg.lower() or "max_execution_time" in error_msg.lower():
                logger.warning(f"SQL 查询超时 ({query_timeout}s): {sql[:80]}...")
                return {
                    "success": False,
                    "error": f"查询超时（超过 {query_timeout} 秒），请简化查询条件",
                    "rows": [], "columns": []
                }
            logger.error(f"SQL 执行失败: {e}")
            return {"success": False, "error": error_msg, "rows": [], "columns": []}
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    def format_as_text(self, result: Dict[str, Any]) -> str:
        """将执行结果格式化为可读文本"""
        if not result.get("success"):
            return f"❌ 查询失败: {result.get('error', '未知错误')}"

        columns = result.get("columns", [])
        rows = result.get("rows", [])
        total = result.get("total", 0)
        returned = result.get("returned", 0)

        if not columns:
            return "查询完成（无返回列）"

        # 计算每列宽度
        col_widths = [len(c) for c in columns]
        for row in rows[:10]:
            for i, val in enumerate(row):
                col_widths[i] = max(col_widths[i], len(str(val)))

        # 构建表格
        lines = []
        sep = " | ".join("-" * w for w in col_widths)

        header = " | ".join(c.ljust(w) for c, w in zip(columns, col_widths))
        lines.append(f"| {header} |")
        lines.append(f"| {sep} |")

        for row in rows:
            vals = " | ".join(str(v).ljust(w) for v, w in zip(row, col_widths))
            lines.append(f"| {vals} |")

        lines.append(f"\n共 {total} 条记录，显示 {returned} 条")
        return "\n".join(lines)

    def format_as_json(self, result: Dict[str, Any]) -> str:
        """将执行结果格式化为 JSON"""
        import json
        return json.dumps(result, ensure_ascii=False, indent=2)


# 全局单例
_executor: Optional[SQLExecutor] = None


def get_sql_executor() -> SQLExecutor:
    global _executor
    if _executor is None:
        _executor = SQLExecutor()
    return _executor
