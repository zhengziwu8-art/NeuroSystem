from src.agents.neuroscience_agent import get_neuroscience_agent

# 定义 20 条测试查询（黄金标准）
test_queries = [
    "connection 表有多少条记录？",
    "找出发射 GABA 的突触连接",
    "突触数量大于 10 的连接有哪些？",
    "查询 AL 脑区的所有连接",
    "每个脑区的平均突触数量",
    "突触数量最多的前 5 个连接",
    "names 表有多少种不同的 group？",
    "查询 root_id 为 720575940625363000 的神经元名称和递质",
    "神经元的平均连接数",
    "哪些神经元在 connection 中出现但 names 表中缺失？",
    "AL 脑区到 MB 脑区的连接数",
    "AL 到 MB 的抑制性连接数",
    "AL 到 MB 中突触数量大于 5 的 GABA 能连接数",
    "LO 到 ME 的连接数",
    "今天天气怎么样？",
    "用 classification 表查 AL 到 MB 的连接数",
    "",
    "每种递质的神经元数量",
    "发出连接最多的前三个神经元",
    "AL 和 MB 之间的相互连接数"
]

agent = get_neuroscience_agent()

for i, query in enumerate(test_queries, 1):
    print(f"\n--- 正在处理查询 {i}/{len(test_queries)}: {query} ---")
    result = agent.execute(query)
    # 根据您的 execute 返回结构调整字段名（假设返回字典包含 'sql' 键）
    if result.get("success"):
        print(f"生成的 SQL 语句: {result['sql']}")
    else:
        print(f"处理失败，状态：{result.get('status')}，消息：{result.get('message')}")