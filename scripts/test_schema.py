"""调试表选择"""
import sys; sys.path.insert(0, "src")
from src.tools.db_schema import get_db_schema, _schema_cache

_schema_cache.clear()  # 清缓存

# 旧表
s1 = get_db_schema(tables=["connection", "neurons", "names", "classification"])
conn_in_old = "connection" in s1[:2000]
new_in_old = "connections_no_threshold" in s1[:2000]
print(f"旧表 schema: connection={conn_in_old}, connections_no_threshold={new_in_old}")

# 新表
_schema_cache.clear()
s2 = get_db_schema(tables=["connections_no_threshold", "neurons", "names", "classification"])
conn_in_new = "connection" in s2[:2000]
new_in_new = "connections_no_threshold" in s2[:2000]
print(f"新表 schema: connection={conn_in_new}, connections_no_threshold={new_in_new}")
