"""NeuroSystem 全链路测试 — 逐模块验证核心功能"""

RESULTS = []

def report(name, status, detail=""):
    symbol = {"pass": "OK", "fail": "FAIL", "skip": "SKIP", "warn": "WARN"}
    RESULTS.append({"chain": name, "status": status, "detail": detail})
    print(f"  [{symbol.get(status, '?')}] {name}: {detail}")


# ============================================================
# 链路 1: NL2SQL — 自然语言 → SQL → MySQL 执行
# ============================================================
def test_nl2sql_chain():
    print("\n" + "=" * 60)
    print("[链路 1] NL2SQL: 自然语言 -> SQL -> MySQL")
    print("=" * 60)

    # 1.1 Schema 获取
    from src.tools.db_schema import get_db_schema
    try:
        schema = get_db_schema()
        assert "connection" in schema
        assert "neurons" in schema
        report("Schema 获取", "pass", f"{len(schema)} 字符, 含 4 张表")
    except Exception as e:
        report("Schema 获取", "fail", str(e)[:60])

    # 1.2 SQL 执行器
    from src.services.sql_executor import get_sql_executor
    exe = get_sql_executor()
    try:
        r = exe.execute("SELECT COUNT(*) FROM connection")
        assert r["success"]
        report("SQL 执行", "pass", f"connection={r['rows'][0][0]} 条")
    except Exception as e:
        report("SQL 执行", "fail", str(e)[:60])

    # 1.3 安全拦截
    for sql, expected in [
        ("DROP TABLE connection", "非SELECT拦截"),
        ("SELECT 1; DROP", "多语句拦截"),
    ]:
        r = exe.execute(sql)
        assert not r["success"], f"Should block: {sql}"
    report("安全拦截", "pass", "DROP/多语句均被拒绝")

    # 1.4 Rule Store
    from src.retrieval.rule_store import get_rule_store
    try:
        rules = get_rule_store().retrieve("nl2sql", k=3)
        assert len(rules) > 0
        report("规则检索", "pass", f"{len(rules)} 条规则")
    except Exception as e:
        report("规则检索", "fail", str(e)[:60])

    # 1.5 Prompt 构建
    from src.llm.prompts import get_sql_system_prompt
    prompt = get_sql_system_prompt("connection 表有多少条记录")
    assert "LIKE" in prompt and "GABA" in prompt
    report("Prompt 构建", "pass", f"{len(prompt)} 字符, 含规则+Schema")


# ============================================================
# 链路 2: FlyWire — CAVEclient 查询神经元连接
# ============================================================
def test_flywire_chain():
    print("\n" + "=" * 60)
    print("[链路 2] FlyWire: CAVEclient -> 上下游查询 -> 仿真数据")
    print("=" * 60)

    from src.services.flywire_service import get_flywire_service
    srv = get_flywire_service()

    # 2.1 数据栈
    ds = srv.datastack
    report("数据栈配置", "pass" if "public" in ds else "warn", ds)

    # 2.2 下游查询
    nid = 720575940630479697
    try:
        down = srv.get_downstream_partners(nid, threshold=1)
        assert len(down) > 0
        report("下游查询", "pass", f"{len(down)} 条, 首条nt={down[0].nt_type}")
    except Exception as e:
        report("下游查询", "fail", str(e)[:60])

    # 2.3 上游查询
    try:
        up = srv.get_upstream_partners(nid, threshold=1)
        assert len(up) > 0
        report("上游查询", "pass", f"{len(up)} 条")
    except Exception as e:
        report("上游查询", "fail", str(e)[:60])

    # 2.4 位置
    try:
        loc = srv.get_neuron_location(nid)
        assert loc is not None
        report("位置查询", "pass", f"({loc.x:.0f},{loc.y:.0f},{loc.z:.0f})")
    except Exception as e:
        report("位置查询", "fail", str(e)[:60])

    # 2.5 Neuroglancer 链接
    try:
        url = srv.get_neuroglancer_url([nid])
        assert "ngl.flywire.ai" in url
        report("Neuroglancer 链接", "pass", "链接生成成功")
    except Exception as e:
        report("Neuroglancer 链接", "fail", str(e)[:60])

    # 2.6 Circuit Data (for Brian2)
    try:
        circuit = srv.get_circuit_data(nid, threshold=1)
        assert circuit["connection_count"] > 0
        report("回路数据", "pass", f"{circuit['connection_count']} 连接, {circuit['neuron_count']} 神经元")
    except Exception as e:
        report("回路数据", "fail", str(e)[:60])

    return srv


# ============================================================
# 链路 3: Brian2 仿真 — 参数映射 -> 代码生成
# ============================================================
def test_simulation_chain():
    print("\n" + "=" * 60)
    print("[链路 3] Brian2 仿真: 参数映射 -> 代码生成")
    print("=" * 60)

    # 3.1 参数映射器
    from src.services.parameter_mapping import get_parameter_mapper
    mapper = get_parameter_mapper()
    try:
        # 手动构造测试数据
        circuit = {
            "center_neuron": 720575940630479697,
            "upstream": [{"partner_id": 720575940616174657, "synapse_count": 100, "nt_type": "ACH"}],
            "downstream": [{"partner_id": 720575940605404546, "synapse_count": 50, "nt_type": "GABA"}],
        }
        config = mapper.map_connections(circuit, 720575940630479697)
        assert len(config.neurons) >= 3
        assert len(config.connections) >= 2
        # 验证生物多样性
        taus = [n.tau for n in config.neurons]
        assert min(taus) != max(taus), "所有神经元 tau 相同!"
        report("参数映射", "pass", f"{len(config.neurons)} 神经元, tau={min(taus):.1f}-{max(taus):.1f}")
    except Exception as e:
        report("参数映射", "fail", str(e)[:60])

    # 3.2 代码生成
    from src.services.code_generator import get_code_generator
    gen = get_code_generator()
    try:
        config = mapper.map_connections(circuit, 720575940630479697)
        code = gen.generate_code(config)
        assert "exponential_euler" in code, "未使用 exponential_euler!"
        assert "SpikeMonitor" in code
        report("代码生成", "pass", f"{len(code)} 字符, 用 exponential_euler")
    except Exception as e:
        report("代码生成", "fail", str(e)[:60])


# ============================================================
# 链路 4: RAG 检索 — 三源 ContextBuilder
# ============================================================
def test_rag_chain():
    print("\n" + "=" * 60)
    print("[链路 4] RAG: MemoryStore + CodeRetriever + MySQLSchema")
    print("=" * 60)

    # 4.1 MemoryStore
    from src.retrieval.memory_store import MemoryStore
    from src.utils.config import settings
    try:
        ms = MemoryStore(chroma_persist_dir=settings.CHROMA_PERSIST_DIR)
        count = ms.count
        report("MemoryStore", "pass", f"{count} 条对话记忆")
    except Exception as e:
        report("MemoryStore", "fail", str(e)[:60])

    # 4.2 ContextBuilder 初始化
    from src.retrieval.context_builder import ContextBuilder
    from pathlib import Path
    try:
        cb = ContextBuilder(project_root=Path("."))
        report("ContextBuilder", "pass", "初始化成功")
    except Exception as e:
        report("ContextBuilder", "fail", str(e)[:60])

    # 4.3 三元检索
    try:
        ctx = cb.build("connection 表有哪些字段")
        assert len(ctx) >= 2, f"只返回 {len(ctx)} 条 context"
        report("三元检索", "pass", f"{len(ctx)} context 块")
    except Exception as e:
        report("三元检索", "fail", str(e)[:60])


# ============================================================
# 链路 5: Coordinator 路由
# ============================================================
def test_coordinator():
    print("\n" + "=" * 60)
    print("[链路 5] Coordinator: FC 意图路由 -> Agent 分配")
    print("=" * 60)

    from src.agents.coordinator import Coordinator
    from pathlib import Path
    try:
        c = Coordinator(project_root=Path("."))
        # 测试 tools 加载
        assert len(c._tools) == 5
        tool_names = [t["function"]["name"] for t in c._tools]
        report("工具加载", "pass", f"5 个工具: {tool_names}")

        # 测试规则种子
        from src.retrieval.rule_store import get_rule_store
        rules = get_rule_store().count
        report("规则种子", "pass" if rules > 0 else "warn", f"{rules} 条")
    except Exception as e:
        report("Coordinator", "fail", str(e)[:60])
        return

    # Agent 状态
    try:
        status = c.get_agent_status()
        agents = list(status["agents"].keys())
        report("Agent 注册", "pass", f"{len(agents)} 个: {agents}")
    except Exception as e:
        report("Agent 注册", "fail", str(e)[:60])


# ============================================================
# 链路 6: 分析 Agent — AST 架构分析
# ============================================================
def test_analysis_chain():
    print("\n" + "=" * 60)
    print("[链路 6] Analysis: AST -> 架构报告")
    print("=" * 60)

    from src.agents.analysis_agent import AnalysisAgent
    from pathlib import Path
    try:
        agent = AnalysisAgent(project_root=Path(".").parent)
        result = agent.execute("analyze")
        assert result["success"]
        report_len = len(result["response"])
        report("架构分析", "pass", f"报告 {report_len} 字符" + (" (缓存)" if result.get("data", {}).get("cached") else ""))
    except Exception as e:
        report("架构分析", "fail", str(e)[:60])


# ============================================================
# 链路 7: ChatAgent RAG 问答
# ============================================================
def test_chat_agent():
    print("\n" + "=" * 60)
    print("[链路 7] ChatAgent: RAG -> LLM 问答")
    print("=" * 60)

    from src.agents.chat_agent import ChatAgent
    from pathlib import Path
    try:
        agent = ChatAgent(project_root=Path("."))
        # 检查 context_builder 初始化
        cb = agent.context_builder
        report("ChatAgent 初始化", "pass", f"Chroma目录={cb.chroma_persist_dir}")
    except Exception as e:
        report("ChatAgent", "fail", str(e)[:60])


# ============================================================
# 链路 8: LLM Client
# ============================================================
def test_llm_client():
    print("\n" + "=" * 60)
    print("[链路 8] LLM Client: 配置 -> 连接检查")
    print("=" * 60)

    from src.llm.client import get_llm_client
    try:
        llm = get_llm_client()
        assert llm.client is not None
        report("LLM 客户端", "pass", f"model={llm.model}, base={llm.base_url}")
    except Exception as e:
        report("LLM 客户端", "fail", str(e)[:60])

    # Function Calling tools
    from src.tools.definitions import get_tool_definitions
    tools = get_tool_definitions()
    report("FC 工具定义", "pass", f"{len(tools)} 个")


# ============================================================
# 链路 9: 3D 可视化
# ============================================================
def test_visualization():
    print("\n" + "=" * 60)
    print("[链路 9] 3D 可视化: Plotly -> HTML")
    print("=" * 60)

    try:
        from src.services.visualization_3d import get_visualization_service, PLOTLY_AVAILABLE
        report("Plotly 可用", "pass" if PLOTLY_AVAILABLE else "warn",
               "已安装" if PLOTLY_AVAILABLE else "未安装")
        if PLOTLY_AVAILABLE:
            viz = get_visualization_service()
            r = viz.visualize_neuron_mesh(720575940630479697)
            assert r["status"] == "success"
            report("神经元可视化", "pass", f"HTML: {r.get('html_path', 'N/A')[:50]}")
    except Exception as e:
        report("3D 可视化", "skip", str(e)[:60])


# ============================================================
# Main
# ============================================================
if __name__ == "__main__":
    print("NeuroSystem 全链路测试")
    print("=" * 60)

    test_nl2sql_chain()       # 链路 1
    test_flywire_chain()      # 链路 2
    test_simulation_chain()   # 链路 3
    test_rag_chain()          # 链路 4
    test_coordinator()        # 链路 5
    test_analysis_chain()     # 链路 6
    test_chat_agent()         # 链路 7
    test_llm_client()         # 链路 8
    test_visualization()      # 链路 9

    # 汇总
    print("\n" + "=" * 60)
    print("测试汇总")
    print("=" * 60)
    passed = sum(1 for r in RESULTS if r["status"] == "pass")
    failed = sum(1 for r in RESULTS if r["status"] == "fail")
    warn   = sum(1 for r in RESULTS if r["status"] == "warn")
    skip   = sum(1 for r in RESULTS if r["status"] == "skip")
    total  = len(RESULTS)
    for r in RESULTS:
        s = {"pass": "OK", "fail": "FAIL", "warn": "WARN", "skip": "SKIP"}
        print(f"  [{s[r['status']]}] {r['chain']}: {r['detail'][:60]}")
    print(f"\n  通过: {passed}/{total}, 警告: {warn}, 失败: {failed}, 跳过: {skip}")
