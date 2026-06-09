# ========== 以下是你原有的导入和代码 ==========
import logging
from src.agents.neuroscience_agent import get_neuroscience_agent

from src.utils.config import settings
logger = logging.getLogger(settings.APP_NAME)
logger.info("测试日志：这条应该写入文件")  # 现在这一条会写入文件了

test_queries = [
    "connection 表的总记录数"
    #, "显示前20条突触数量大于5的连接",
    # "GABA能神经元发出的所有连接",
    # "同时属于AL和LH脑区的神经元有哪些？",
    # "每个脑区（group）的最大突触数量",
    # "连接数最少的5个神经元",
    # "从AL到MB的突触总数",
    # "查找名称中包含 'Mi' 的神经元",
    # "哪些神经元既不是GABA也不是ACH能？",
    # "LO脑区到MB脑区的连接中，突触数量大于10的有多少条？",
    # "显示names表中group字段的所有可能取值",
    # "请给出一个查询所有数据的语句",
    # "查找没有递质预测信息的神经元",
    # "AL脑区内部神经元之间的连接数",
    # "突触数量在5到20之间的连接",
    # "每种递质的平均突触数量",
    # "显示names表的前100行",
    # "哪个脑区（group）的神经元最多？",
    # "帮我写一个删除表的SQL",
    # "用中文回答：果蝇有多少条腿？"
    # ,"果蝇蘑菇体有哪些主要的神经元类型"
]

agent = get_neuroscience_agent()

for i, query in enumerate(test_queries, 1):
    print(f"\n--- 正在处理查询 {i}/{len(test_queries)}: {query} ---")
    result = agent.execute(query)
    if result.get("success"):
        print(f"生成的 SQL 语句: {result['sql']}")
    else:
        print(f"处理失败，消息：{result.get('message')}")


