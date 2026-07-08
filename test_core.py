# -*- coding: utf-8 -*-
"""
NeuroSystem 核心业务快速测试
测试范围：所有模块的导入、初始化、不依赖外部API的业务逻辑
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

SEP = "=" * 60
P = "[PASS]"
S = "[SKIP]"
F = "[FAIL]"
results = []

def test(name, fn):
    try:
        fn()
        results.append((name, True, ""))
    except Exception as e:
        import traceback
        traceback.print_exc()
        results.append((name, False, str(e)))

print(SEP)
print(" NeuroSystem 核心业务快速测试")
print(SEP)

# ---- 1. 配置加载 ----
def t1():
    from src.utils.config import settings
    assert settings.APP_NAME
    assert settings.LLM_MODEL
    print(f"  {P} APP: {settings.APP_NAME}")
    print(f"  {P} LLM: {settings.LLM_MODEL}")
    print(f"  {P} API: {settings.API_HOST}:{settings.API_PORT}")
    print(f"  {P} API_KEY: {'已设置' if settings.DEEPSEEK_API_KEY else '未设置'}")
test("配置加载", t1)

# ---- 2. 日志系统 ----
def t2():
    from src.utils.logger import logger
    logger.info("日志系统测试通过")
    print(f"  {P} 日志系统正常")
test("日志系统", t2)

# ---- 3. 重试装饰器 ----
def t3():
    from src.utils.retry import retry
    @retry(max_retries=1)
    def dummy(): return "ok"
    assert dummy() == "ok"
    print(f"  {P} 重试装饰器正常")
test("重试装饰器", t3)

# ---- 4. 数据模型 ----
def t4():
    from src.schemas.models import QueryRequest, QueryResponse, TaskType
    req = QueryRequest(query="test", session_id="s1")
    assert req.query == "test"
    assert req.session_id == "s1"
    print(f"  {P} QueryRequest")
    print(f"  {P} TaskType: {[t.value for t in TaskType]}")
test("Pydantic模型", t4)

# ---- 5. FC工具定义 ----
def t5():
    from src.tools.definitions import get_tool_definitions
    tools = get_tool_definitions()
    assert len(tools) == 5
    names = [t["function"]["name"] for t in tools]
    print(f"  {P} 5个工具: {names}")
test("FC工具定义", t5)

# ---- 6. 所有Agent导入与实例化 ----
def t6():
    from src.agents.neuroscience_agent import NeuroscienceAgent
    from src.agents.flywire_agent import FlyWireAgent
    from src.agents.chat_agent import ChatAgent
    from src.agents.analysis_agent import AnalysisAgent
    from src.agents.coordinator import Coordinator
    from src.agents.base_agent import BaseAgent

    n = NeuroscienceAgent()
    f = FlyWireAgent()
    a = AnalysisAgent(project_root=Path.cwd())
    c = ChatAgent(project_root=Path.cwd())
    coord = Coordinator()

    assert isinstance(n, BaseAgent)
    assert isinstance(f, BaseAgent)
    assert isinstance(a, BaseAgent)
    assert isinstance(c, BaseAgent)

    print(f"  {P} NeuroscienceAgent: {n.name}")
    print(f"  {P} FlyWireAgent: {f.name}")
    print(f"  {P} AnalysisAgent: {a.name}")
    print(f"  {P} ChatAgent: {c.name}")

    # Coordinator agent status
    status = coord.get_agent_status()
    for name, info in status["agents"].items():
        print(f"  {P} Coordinator Agent: {name} ({info['status']})")
test("Agent导入与实例化", t6)

# ---- 7. AnalysisAgent 实际执行 ----
def t7():
    from src.agents.analysis_agent import AnalysisAgent
    agent = AnalysisAgent(project_root=Path.cwd())
    result = agent.execute("analyze")
    assert result.get("success") == True
    assert len(result.get("response", "")) > 100
    print(f"  {P} 架构分析成功, 报告长度: {len(result['response'])} 字符")
    print(f"  {P} 缓存状态: {result.get('data', {}).get('cached')}")
test("AnalysisAgent执行", t7)

# ---- 8. MemoryStore 对话记忆 ----
def t8():
    from src.retrieval.memory_store import MemoryStore
    store = MemoryStore()
    store.save("什么是突触可塑性", "突触可塑性是指突触连接在强度上的可调节特性...")
    results = store.query("突触可塑性")
    assert len(results) > 0
    print(f"  {P} 保存/检索成功, 结果数: {len(results)}")
test("对话记忆", t8)

# ---- 9. RuleStore 业务规则 ----
def t9():
    from src.retrieval.rule_store import get_rule_store
    store = get_rule_store()
    print(f"  {P} 规则总数: {store.count}")
    rules = store.retrieve("nl2sql", k=2)
    if rules:
        print(f"  {P} nl2sql规则: {rules[0][:60]}...")
test("业务规则", t9)

# ---- 10. LLM客户端 ----
def t10():
    from src.llm.client import get_llm_client
    llm = get_llm_client()
    assert llm.model
    print(f"  {P} 模型: {llm.model}")
    print(f"  {P} Base URL: {llm.base_url}")
    print(f"  {P} Temperature: {llm.temperature}")
test("LLM客户端", t10)

# ---- 11. LLM Prompt模板 ----
def t11():
    from src.llm.prompts import get_sql_system_prompt
    prompt = get_sql_system_prompt("查找发射GABA的神经元")
    assert len(prompt) > 50
    print(f"  {P} SQL Prompt 生成成功 ({len(prompt)} 字符)")
test("LLM提示词", t11)

# ---- 12. 服务层模块 ----
def t12():
    from src.services.sql_executor import get_sql_executor
    from src.services.flywire_service import get_flywire_service
    from src.services.code_generator import get_code_generator
    from src.services.simulation_runner import get_simulation_runner
    from src.services.visualization_3d import get_visualization_service
    from src.services.parameter_mapping import ParameterMapper

    mapper = ParameterMapper()
    print(f"  {P} sql_executor")
    print(f"  {P} flywire_service")
    print(f"  {P} code_generator")
    print(f"  {P} simulation_runner")
    print(f"  {P} visualization_3d")
    print(f"  {P} ParameterMapper (scaling: {mapper.scaling_factor})")
test("服务层模块", t12)

# ---- 13. 数据库Schema获取 ----
def t13():
    try:
        from src.tools.db_schema import get_db_schema
        schema = get_db_schema()
        print(f"  {P} MySQL Schema 获取成功 ({len(schema)} 字符)")
    except Exception as e:
        print(f"  {S} MySQL不可用: {e}")
test("数据库Schema", t13)

# ---- 14. RAG ContextBuilder ----
def t14():
    from src.retrieval.context_builder import ContextBuilder
    builder = ContextBuilder(project_root=Path.cwd())
    context = builder.build("什么是神经科学")
    print(f"  {P} ContextBuilder: {len(context)} 条系统消息")
    # Show types
    for c in context:
        print(f"      role={c['role']}, content len={len(c['content'])}")
test("三源RAG ContextBuilder", t14)

# ---- 15. LLM Intent Detection (降级测试) ----
def t15():
    from src.llm.client import get_llm_client
    from src.tools.definitions import get_tool_definitions
    llm = get_llm_client()
    tools = get_tool_definitions()
    intent = llm.detect_intent("查找GABA神经元", tools)
    # Due to invalid API key, it should fallback to chat
    print(f"  {P} 意图检测结果: {intent['name']}")
    assert intent["name"] in ["chat", "nl2sql", "flywire_query", "run_simulation", "analyze_architecture"]
test("意图检测(降级)", t15)

# ---- 16. FastAPI应用 ----
def t16():
    from src.llm.api import app
    routes = [r.path for r in app.routes if hasattr(r, "path")]
    print(f"  {P} FastAPI 应用加载成功")
    print(f"  {P} 路由数量: {len(routes)}")
test("FastAPI网关", t16)

# ---- 结果汇总 ----
print(f"\n{SEP}")
passed = sum(1 for r in results if r[1])
failed = sum(1 for r in results if not r[1])
print(f" 测试结果: {passed}/{len(results)} 通过, {failed} 失败")
if failed > 0:
    for name, ok, err in results:
        if not ok:
            print(f"  [FAIL] {name}: {err}")
print(SEP)
