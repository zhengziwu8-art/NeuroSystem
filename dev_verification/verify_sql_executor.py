"""
[verify_sql_executor.py] SQL 执行器安全检查

功能:
  验证 SQLExecutor 能否正常实例化，以及安全拦截机制是否生效。
  **不连接真实数据库**，仅验证非 SELECT 语句被正确拒绝。

输入:
  无（自动读取 settings 中的数据库配置，但本测试不实际连接）

输出:
  - SQLExecutor instance: True / False
  - Reject non-select: True（表示安全拦截生效）

依赖:
  - pymysql 包
  - src.utils.config.settings（DB_HOST / DB_NAME 等）

典型失败原因:
  - pymysql 未安装
  - settings 配置加载失败
"""
from src.services.sql_executor import SQLExecutor, get_sql_executor


def run():
    ex = get_sql_executor()
    print("SQLExecutor instance:", isinstance(ex, SQLExecutor))

    # Non-SELECT should be rejected
    r = ex.execute("DROP TABLE users;")
    print("Reject non-select:", not r.get("success", True))


if __name__ == "__main__":
    run()
