"""
[评估] NeuroSystem 综合评测脚本
测量:
  - 系统资源 (CPU/内存)
  - 各组件延迟 (LLM/SQL/Chroma)
  - 端到端响应时间
  - SQL 准确率 (用有确定答案的查询)
注意: 模型参数/训练指标不适用 (DeepSeek 是黑盒 API)
"""
import time
import sys
import io
from pathlib import Path

# Windows GBK 终端兼容
if sys.stdout.encoding and "gbk" in sys.stdout.encoding.lower():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# 项目根目录 = tools/../ = NeuroSystem/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))  # 使 from src.xxx 可用

# ── 测试查询集 ──────────────────────────────────────
KNOWN_QUERIES = [
    # (query, expected_sql_check, description)
    ("connection 表有多少条记录？", "COUNT", "计数查询"),
    ("connection 表的前 5 条数据", "LIMIT 5", "分页查询"),
    ("找出发射 GABA 的突触连接", "GABA", "递质查询"),
]

CONTEXTUAL_QUERIES = [
    "什么是突触可塑性？",
    "分析项目的依赖关系",
    "给我讲讲神经科学",
]


def measure_resource_usage():
    """测量基础资源占用"""
    import psutil
    import os

    proc = psutil.Process(os.getpid())
    cpu_percent = proc.cpu_percent(interval=0.5)
    mem_info = proc.memory_info()
    mem_mb = mem_info.rss / 1024 / 1024

    # IO 计数
    io_counters = proc.io_counters() if hasattr(proc, 'io_counters') else None
    io_read_mb = io_counters.read_bytes / 1024 / 1024 if io_counters else 0
    io_write_mb = io_counters.write_bytes / 1024 / 1024 if io_counters else 0

    return {
        "cpu_percent": cpu_percent,
        "memory_mb": mem_mb,
        "io_read_mb": io_read_mb,
        "io_write_mb": io_write_mb,
    }


def benchmark_component(component, setup_fn, run_fn, iterations=5):
    """通用微基准测试"""
    instance = setup_fn()
    latencies = []
    errors = 0
    for _ in range(iterations):
        t0 = time.perf_counter()
        try:
            run_fn(instance)
            latencies.append(time.perf_counter() - t0)
        except Exception as e:
            errors += 1
            latencies.append(None)
    successes = [l for l in latencies if l is not None]
    return {
        "avg_latency_s": sum(successes) / len(successes) if successes else None,
        "min_latency_s": min(successes) if successes else None,
        "max_latency_s": max(successes) if successes else None,
        "error_rate": errors / iterations,
    }


def benchmark_sql():
    """SQL 执行微基准"""
    from src.services.sql_executor import get_sql_executor
    ex = get_sql_executor()
    sqls = [
        "SELECT COUNT(*) AS cnt FROM connection",
        "SELECT * FROM connection LIMIT 5",
        "SELECT DISTINCT nt_type FROM connection",
    ]
    results = []
    for sql in sqls:
        t0 = time.perf_counter()
        r = ex.execute(sql)
        elapsed = time.perf_counter() - t0
        results.append({"sql": sql[:40], "latency_s": elapsed, "success": r["success"], "rows": r["total"]})
    return results


def benchmark_llm():
    """LLM 调用微基准（只测延迟，不计费）"""
    from src.llm.client import get_llm_client
    llm = get_llm_client()
    results = []

    # 简单 chat（测基础延迟）
    t0 = time.perf_counter()
    try:
        llm.chat([{"role": "user", "content": "hi"}])
        elapsed = time.perf_counter() - t0
        results.append({"type": "简单聊天", "latency_s": elapsed, "success": True})
    except Exception as e:
        results.append({"type": "简单聊天", "latency_s": time.perf_counter() - t0, "success": False, "error": str(e)})

    # Function Calling（测路由延迟）
    from src.tools.definitions import get_tool_definitions
    t0 = time.perf_counter()
    try:
        tools = get_tool_definitions()
        llm.detect_intent("connection 表有多少条记录？", tools)
        elapsed = time.perf_counter() - t0
        results.append({"type": "FC 路由", "latency_s": elapsed, "success": True})
    except Exception as e:
        results.append({"type": "FC 路由", "latency_s": time.perf_counter() - t0, "success": False, "error": str(e)})

    return results


def test_known_query(query, expected_kw, description):
    """测试已知查询的 NL2SQL 准确率"""
    from src.agents.coordinator import Coordinator
    coord = Coordinator()
    t0 = time.perf_counter()
    result = coord.process_query(query)
    elapsed = time.perf_counter() - t0

    sql = result.get("sql", "")
    success = result.get("success", False)
    sql_correct = expected_kw.upper() in sql.upper() if sql else False
    response_empty = "共 0 条记录" in result.get("response", "")

    return {
        "query": query[:40],
        "description": description,
        "latency_s": elapsed,
        "success": success,
        "sql_generated": bool(sql),
        "sql_contains_expected": sql_correct,
        "response_empty": response_empty,
        "agent_used": result.get("agent_used"),
        "retry_count": result.get("retry_count", 0),
    }


def measure_chroma_usage():
    """测量 ChromaDB 占用"""
    from src.retrieval.memory_store import MemoryStore
    from src.utils.config import settings
    import os

    chroma_path = PROJECT_ROOT / settings.CHROMA_PERSIST_DIR
    if chroma_path.exists():
        total_size = sum(f.stat().st_size for f in chroma_path.rglob("*") if f.is_file())
        return {"chroma_path": str(chroma_path), "chroma_size_mb": total_size / 1024 / 1024}
    return {"chroma_path": str(chroma_path), "chroma_size_mb": 0}


def main():
    print("=" * 60)
    print("  NeuroSystem 综合评测报告")
    print(f"  时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # 1. 系统资源
    print("\n┌─ 系统资源 ──────────────────────────────┐")
    try:
        res = measure_resource_usage()
        for k, v in res.items():
            print(f"  {k}: {v:.2f}")
    except Exception as e:
        print(f"  （资源测量失败: {e}，请 pip install psutil）")
    print("└──────────────────────────────────────────┘")

    # 2. Chroma 占用
    print("\n┌─ ChromaDB ───────────────────────────────┐")
    try:
        ch = measure_chroma_usage()
        for k, v in ch.items():
            print(f"  {k}: {v}")
    except Exception as e:
        print(f"  （测量失败: {e}）")
    print("└──────────────────────────────────────────┘")

    # 3. SQL 微基准
    print("\n┌─ SQL 执行延迟 ──────────────────────────┐")
    try:
        for r in benchmark_sql():
            if r["success"]:
                print(f"  {r['sql'][:35]:35s} {r['latency_s']*1000:6.1f}ms  ({r['rows']} rows)")
            else:
                print(f"  {r['sql'][:35]:35s}  FAILED")
    except Exception as e:
        print(f"  （SQL 基准失败: {e}）")
    print("└──────────────────────────────────────────┘")

    # 4. LLM 微基准
    print("\n┌─ LLM 调用延迟 ──────────────────────────┐")
    try:
        for r in benchmark_llm():
            if r["success"]:
                print(f"  {r['type']:20s} {r['latency_s']*1000:8.1f}ms")
            else:
                print(f"  {r['type']:20s}  FAILED: {r.get('error', '')}")
    except Exception as e:
        print(f"  （LLM 基准失败: {e}）")
    print("└──────────────────────────────────────────┘")

    # 5. 已知查询准确率
    print("\n┌─ NL2SQL 已知查询评测 ───────────────────┐")
    passed = 0
    total = len(KNOWN_QUERIES)
    for q, expected, desc in KNOWN_QUERIES:
        r = test_known_query(q, expected, desc)
        status = "[OK]" if r["sql_contains_expected"] else "[FAIL]"
        retry = f" (重试{r['retry_count']}次)" if r["retry_count"] else ""
        print(f"  [{status}] {desc:15s} {r['latency_s']*1000:7.1f}ms{retry}")
        print(f"        SQL含预期: {r['sql_contains_expected']}  Agent: {r['agent_used']}")
        if r["sql_generated"]:
            print(f"        SQL: {r.get('sql', 'N/A')[:60]}")
        if r["response_empty"]:
            print(f"        ⚠ 返回空结果")
        if r["sql_contains_expected"]:
            passed += 1
    print(f"  SQL准确率: {passed}/{total} = {passed/total*100:.0f}%")
    print("└──────────────────────────────────────────┘")

    # 6. 端到端延迟（带上下文的查询）
    print("\n┌─ 端到端总延迟 ──────────────────────────┐")
    try:
        from src.agents.coordinator import Coordinator
        coord = Coordinator()
        for query in CONTEXTUAL_QUERIES:
            t0 = time.perf_counter()
            result = coord.process_query(query)
            elapsed = time.perf_counter() - t0
            status = "OK" if result.get("success") else "FAIL"
            print(f"  [{status}] {query[:30]:30s} {elapsed*1000:8.1f}ms  ({result.get('agent_used', '?'):15s})")
    except Exception as e:
        print(f"  （端到端基准失败: {e}）")
    print("└──────────────────────────────────────────┘")


if __name__ == "__main__":
    main()
