"""
[🟢 工具] 数据库结构获取工具
重要性: ⭐ (辅助工具)
调用方: NeuroscienceAgent
功能: 连接 MySQL 获取表结构描述文本，用于 NL2SQL Prompt 构建
"""
import pymysql
from typing import Dict, List, Optional
from ..utils.logger import logger

def get_db_schema(
    host: str = 'localhost',
    user: str = 'root',
    password: str = '',
    database: str = 'flywire',
    tables: Optional[List[str]] = None
) -> str:
    """
    获取 MySQL 数据库指定表的 schema 信息，返回适合 LLM 阅读的文本。

    密码优先使用传入值，否则从全局配置读取。

    Args:
        host: 数据库主机
        user: 用户名
        password: 密码（留空则从 config.settings 读取 DB_PASSWORD）
        database: 数据库名
        tables: 要获取的表名列表，默认为 ['connection', 'classification']

    Returns:
        格式化后的 schema 描述字符串
    """
    if not password:
        from ..utils.config import settings
        password = settings.DB_PASSWORD or ""
    if tables is None:
        tables = ['connection', 'neurons', 'names','classification']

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

            # 在循环外部预先获取 neuropil 的不同取值（建议做一次查询）
            neuropil_samples_str = ""
            if table_name == "connection":
                try:
                    cursor.execute("SELECT DISTINCT neuropil FROM connection ORDER BY neuropil")
                    samples = [row[0] for row in cursor.fetchall()]
                    sample_limit = 50  # 控制显示数量，避免 Prompt 过长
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
                # ... 其他标记（主键、非空等） ...
                schema_parts.append(line)

            # 获取表的大致行数（可选，帮助 LLM 了解数据量）
            cursor.execute(f"SELECT COUNT(*) FROM `{table_name}`")
            row_count = cursor.fetchone()[0]
            schema_parts.append(f"   当前记录数: {row_count}")

            # 获取索引信息（可选）
            cursor.execute(f"SHOW INDEX FROM `{table_name}`")
            indexes = cursor.fetchall()
            if indexes:
                idx_names = set(idx[2] for idx in indexes)  # Key_name
                schema_parts.append(f"   索引: {', '.join(idx_names)}")

        return '\n'.join(schema_parts)

    except Exception as e:
        return f"获取数据库 schema 失败: {str(e)}"
    finally:
        if conn:
            conn.close()


# 使用示例
if __name__ == "__main__":
    schema_text = get_db_schema()
    print(schema_text)