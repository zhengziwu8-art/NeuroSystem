"""综合功能测试"""
import sys
from pathlib import Path
_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "src"))

print("=" * 55)
print("功能测试报告")
print("=" * 55)

# ── 1. 重试机制测试 ────────────────────────────────
from src.utils.retry import retry
call_count = 0

@retry(max_retries=2, base_delay=0.01)
def flaky_fn():
    global call_count
    call_count += 1
    if call_count < 2:
        raise ConnectionError("模拟失败")
    return "ok"

result = flaky_fn()
print(f"[重试] {'✅' if result == 'ok' and call_count == 2 else '❌'} "
      f"调用{call_count}次后成功")

# ── 2. 规则检索测试 ─────────────────────────────────
from src.retrieval.rule_store import get_rule_store
rs = get_rule_store()
total = rs.count
nl2sql = rs.retrieve("nl2sql")
print(f"[规则] {'✅' if total > 0 else '❌'} 共{total}条, "
      f"nl2sql含{len(nl2sql)}条")
has_like = any("LIKE" in r for r in nl2sql)
print(f"      {'✅' if has_like else '❌'} nl2sql规则含'LIKE'提示")

# ── 3. 记忆存储测试 ─────────────────────────────────
from src.retrieval.memory_store import MemoryStore
from src.utils.config import settings
m = MemoryStore(chroma_persist_dir=settings.CHROMA_PERSIST_DIR)
before = m.count
m.save("诊断测试", "测试回复")
after = m.count
print(f"[记忆] {'✅' if after > before else '❌'} "
      f"保存前{before}→保存后{after}")
# 查询刚保存的内容
hits = m.query("诊断测试")
print(f"      {'✅' if len(hits) > 0 else '❌'} 语义检索返回{len(hits)}条")

# ── 4. Coordinator 路由测试 ─────────────────────────
from unittest.mock import patch, MagicMock
from src.agents.coordinator import Coordinator
c = Coordinator()

test_cases = [
    ("chat", {"name": "chat", "arguments": {"message": "hi"}}),
    ("nl2sql", {"name": "nl2sql", "arguments": {"query": "count?"}}),
    ("analyze_architecture", {"name": "analyze_architecture", "arguments": {}}),
    ("flywire_query", {"name": "flywire_query", "arguments": {"action": "downstream", "neuron_id": "720575940621039145"}}),
    ("run_simulation", {"name": "run_simulation", "arguments": {"neuron_id": "720575940621039145"}}),
]

all_routed = True
for expected, intent in test_cases:
    with patch("src.agents.coordinator.get_llm_client") as mock_get:
        mock_llm = MagicMock()
        mock_llm.detect_intent.return_value = intent
        mock_get.return_value = mock_llm
        with patch("src.agents.coordinator.NeuroscienceAgent.execute") as me:
            me.return_value = {"success": True, "response": "ok"}
            with patch("src.agents.coordinator.FlyWireAgent.execute") as fe:
                fe.return_value = {"success": True, "response": "ok"}
                with patch("src.agents.coordinator.AnalysisAgent.execute") as ae:
                    ae.return_value = {"success": True, "response": "ok"}
                    with patch("src.agents.coordinator.ChatAgent.execute") as ce:
                        ce.return_value = {"success": True, "response": "ok"}
                        result = c.process_query("test")
                        routed = result.get("agent_used") == expected
                        if not routed:
                            all_routed = False
                            print(f"[路由] ❌ {expected}→实际{result.get('agent_used')}")
                        else:
                            print(f"[路由] ✅ {expected}")

print(f"[路由] {'✅ 全部5个工具路由正确' if all_routed else '❌ 存在路由错误'}")

# ── 5. Token 截断测试 ──────────────────────────────
from src.agents.base_agent import BaseAgent

class TestAgent(BaseAgent):
    def execute(self, task, context=None):
        return {}

ta = TestAgent("test")
# 填充大量历史
for i in range(100):
    ta._conversation_history.append({"role": "user", "content": "x" * 200})
    ta._conversation_history.append({"role": "assistant", "content": "y" * 200})

truncated = ta._truncate_history()
total_chars = sum(len(m.get("content", "")) for m in truncated)
print(f"[Token截断] {'✅' if total_chars <= ta.MAX_HISTORY_TOKENS * 6 else '❌'} "
      f"原始200条→截断后{len(truncated)}条, "
      f"约{total_chars//4}tokens(预算{ta.MAX_HISTORY_TOKENS})")

# ── 6. SQL执行器安全测试 ────────────────────────────
from src.services.sql_executor import SQLExecutor
ex = SQLExecutor()
non_select = ex.execute("DELETE FROM connection")
print(f"[SQL安全] {'✅' if not non_select['success'] else '❌'} "
      f"非SELECT被拒绝: {non_select.get('error')}")

# ── 7. 配置验证测试 ────────────────────────────────
from src.utils.config import Settings
s = Settings()
print(f"[配置] {'✅' if s.LLM_MODEL else '❌'} LLM_MODEL={s.LLM_MODEL}")
print(f"      {'✅' if s.CHROMA_PERSIST_DIR else '❌'} CHROMA={s.CHROMA_PERSIST_DIR}")
print(f"      {'✅' if s.DB_HOST else '❌'} DB_HOST={s.DB_HOST}")

# ── 8. 文件完整性 ──────────────────────────────────
root = _ROOT
expected = [
    "main.py", ".env", ".env.example",
    "src/agents/coordinator.py",
    "src/agents/neuroscience_agent.py",
    "src/agents/flywire_agent.py",
    "src/agents/analysis_agent.py",
    "src/agents/chat_agent.py",
    "src/agents/base_agent.py",
    "src/llm/client.py", "src/llm/api.py", "src/llm/prompts.py",
    "src/tools/definitions.py", "src/tools/db_schema.py",
    "src/services/sql_executor.py", "src/services/simulation_runner.py",
    "src/services/flywire_service.py", "src/services/code_generator.py",
    "src/services/parameter_mapping.py", "src/services/visualization_3d.py",
    "src/retrieval/rule_store.py", "src/retrieval/memory_store.py",
    "src/retrieval/context_builder.py", "src/retrieval/retriever.py",
    "src/retrieval/mysql_schema.py",
    "src/analysis/arch_analyzer.py", "src/analysis/code_indexer.py",
    "src/utils/config.py", "src/utils/logger.py", "src/utils/retry.py",
    "docs/architecture.md", "docs/task_rules.md",
]
all_ok = all((root / f).exists() for f in expected)
missing = [f for f in expected if not (root / f).exists()]
print(f"[文件] {'✅ 全部32个核心文件存在' if all_ok else '❌ 缺少文件'}")
if missing:
    for f in missing:
        print(f"      缺少: {f}")

# ── 9. 死代码复查 ──────────────────────────────────
dead = ["src/knowledge", "src/memory", "src/database",
        "src/llm/models.py", "src/tools/langchain_tools.py",
        "templates", "configs/config.yaml", "tokentest.py", "_others"]
found = [d for d in dead if (root / d).exists()]
print(f"[死代码] {'✅ 全部已清理' if not found else '❌ 残留: ' + str(found)}")

print()
print("=" * 55)
print("测试完成")
print("=" * 55)
