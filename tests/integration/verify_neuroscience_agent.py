"""
[verify_neuroscience_agent.py] NL2SQL Agent 烟雾测试

功能:
  验证 NeuroscienceAgent 的完整执行路径：
  获取数据库 Schema → LLM 生成 SQL → 提取 SQL → 返回结果。
  **会实际调用 DeepSeek API 和 MySQL 数据库。**

输入:
  无（内部构造一条自然语言查询 "count connections where neuropil = 'CA1'"）

输出:
  - NeuroscienceAgent instance: True / False
  - execute returned success: True（链路通畅）
  - sql: 生成的 SQL 语句（如 SELECT COUNT(*) FROM connection WHERE neuropil = 'CA1'）

依赖:
  - DeepSeek API（需要有效的 DEEPSEEK_API_KEY）
  - MySQL 数据库（需要正确的 DB_HOST / DB_NAME 等配置）
  - src.llm.client / src.services.sql_executor / src.tools.db_schema

典型失败原因:
  - API 密钥无效或网络不通
  - 数据库连接失败
  - LLM 返回非 SQL 内容导致提取失败
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.agents.neuroscience_agent import get_neuroscience_agent, NeuroscienceAgent


def run():
    agent = get_neuroscience_agent()
    print("NeuroscienceAgent instance:", isinstance(agent, NeuroscienceAgent))

    res = agent.execute("count connections where neuropil = 'CA1'", context={})
    print("execute returned success:", res.get("success"))
    print("sql:", res.get("sql"))


if __name__ == "__main__":
    run()
