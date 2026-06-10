from src.agents.neuroscience_agent import get_neuroscience_agent

agent = get_neuroscience_agent()
while True:
    user_input = input("\n请输入查询（输入 exit 退出）: ")
    if user_input.lower() == "exit":
        break
    result = agent.execute(user_input)
    print("生成的 SQL 语句:", result["sql"])