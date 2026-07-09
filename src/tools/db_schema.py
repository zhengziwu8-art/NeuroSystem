"""
[🟢 工具] 数据库结构获取工具
重要性: ⭐ (辅助工具)
调用方: NeuroscienceAgent
功能: 连接 MySQL 获取表结构描述文本，用于 NL2SQL Prompt 构建
首次调用后缓存结果 300 秒，避免每次 NL2SQL 都重复查询 20+ 次。
"""
import pymysql
import time
from typing import Dict, List, Optional
from ..utils.logger import logger

# ──  schema 缓存 ──
_schema_cache: dict = {"text": "", "cache_key": "", "timestamp": 0}
_NEUROPIL_CACHE: dict = {"values": [], "timestamp": 0}
_CACHE_TTL = 300  # 缓存有效期 5 分钟


def get_db_schema(
    host: str = 'localhost',
    user: str = 'root',
    password: str = '',
    database: str = 'flywire',
    tables: Optional[List[str]] = None
) -> str:
    """
    获取 MySQL 数据库指定表的 schema 信息，返回适合 LLM 阅读的文本。
    结果缓存 300 秒，缓存期内直接返回上次结果。

    密码优先使用传入值，否则从全局配置读取。

    Args:
        host: 数据库主机
        user: 用户名
        password: 密码（留空则从 config.settings 读取 DB_PASSWORD）
        database: 数据库名
        tables: 要获取的表名列表，默认为 ['connection', 'neurons', 'names', 'classification']

    Returns:
        格式化后的 schema 描述字符串
    """
    # ── 检查缓存（按 tables 参数区分） ──────────────
    cache_key = "_".join(tables or [])
    now = time.time()
    if _schema_cache.get("text") and _schema_cache.get("cache_key") == cache_key \
       and (now - _schema_cache["timestamp"] < _CACHE_TTL):
        logger.debug(f"使用缓存的 schema 描述 (key={cache_key})")
        return _schema_cache["text"]

    if not password:
        from ..utils.config import settings
        password = settings.DB_PASSWORD or ""
    if tables is None:
        tables = ['connection', 'connections_no_threshold', 'neurons', 'names', 'classification']

    conn = None
    try:
        conn = pymysql.connect(
            host=host,
            user=user,
            password=password,
            database=database,
            charset='utf8mb4'
        )
        cursor = conn.cursor()

        schema_parts = [f"数据库 '{database}' 的表结构如下：\n"]

        for table_name in tables:
            try:
                _fetch_table_schema(cursor, database, table_name, schema_parts)
            except Exception as e:
                logger.warning(f"获取表 {table_name} 结构失败（继续处理其他表）: {e}")
                schema_parts.append(f"\n## 表名: {table_name} (获取失败: {e})")

        result = '\n'.join(schema_parts)
        _schema_cache["text"] = result
        _schema_cache["cache_key"] = cache_key
        _schema_cache["timestamp"] = time.time()
        return result

    except Exception as e:
        _schema_cache["text"] = ""  # 出错时清除缓存
        return f"获取数据库 schema 失败: {str(e)}"
    finally:
        if conn:
            conn.close()


def _fetch_table_schema(cursor, database: str, table_name: str, schema_parts: list):
    """获取单张表的 schema（内部函数，不计入总异常处理）"""
    # 获取表的列信息
    cursor.execute(f"DESCRIBE `{table_name}`")
    columns = cursor.fetchall()

    # 获取表的注释（可选）
    cursor.execute(f"""
        SELECT table_comment 
        FROM information_schema.tables 
        WHERE table_schema = '{database}' AND table_name = '{table_name}'
    """)
    table_comment_row = cursor.fetchone()
    table_comment = table_comment_row[0] if table_comment_row and table_comment_row[0] else ""

    schema_parts.append(f"\n## 表名: {table_name}")
    if table_comment:
        schema_parts.append(f"   说明: {table_comment}")
    schema_parts.append("   字段列表:")

    # 获取 neuropil 不同取值
    neuropil_samples_str = ""
    if table_name == "connection":
        try:
            cursor.execute("SELECT DISTINCT neuropil FROM connection ORDER BY neuropil")
            samples = [row[0] for row in cursor.fetchall()]
            sample_limit = 50
            sample_str = ", ".join(f"'{v}'" for v in samples[:sample_limit])
            total_count = len(samples)
            if total_count > sample_limit:
                neuropil_samples_str = f"  // 可能值示例: {sample_str} ... 等共 {total_count} 种"
            else:
                neuropil_samples_str = f"  // 可能值示例: {sample_str}"
        except Exception as e:
            logger.warning(f"获取 neuropil 样例失败: {e}")

    for col in columns:
        field, col_type, null, key, default, extra = col
        line = f"      - {field} ({col_type})"
        if field == "neuropil" and neuropil_samples_str:
            line += neuropil_samples_str
        schema_parts.append(line)

    # 获取表的大致行数
    cursor.execute(f"SELECT COUNT(*) FROM `{table_name}`")
    row_count = cursor.fetchone()[0]
    schema_parts.append(f"   当前记录数: {row_count}")

    # 获取索引信息
    cursor.execute(f"SHOW INDEX FROM `{table_name}`")
    indexes = cursor.fetchall()
    if indexes:
        idx_names = set(idx[2] for idx in indexes)
        schema_parts.append(f"   索引: {', '.join(idx_names)}")


# 使用示例
if __name__ == "__main__":
    schema_text = get_db_schema()
    print(schema_text)