"""验证 MySQL 表选择逻辑"""
from src.agents.neuroscience_agent import get_neuroscience_agent

agent = get_neuroscience_agent()

# 旧表模式
r1 = agent.execute("connection表有多少条记录", {"mysql_table": "old"})
s1 = r1.get("sql", "")
print(f"旧表模式:")
print(f"  SQL: {s1[:100]}...")
print(f"  使用 connection: {'connection' in s1 and 'connections_no_threshold' not in s1}")

# 新表模式
r2 = agent.execute("connection表有多少条记录", {"mysql_table": "new"})
s2 = r2.get("sql", "")
print(f"\n新表模式:")
print(f"  SQL: {s2[:100]}...")  
print(f"  使用新 connections: {'connections_no' in s2}")

print(f"\nOK" if r1.get("success") else f"\nFAIL")
