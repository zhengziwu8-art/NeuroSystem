"""
CAVE 链路测试 — 模拟 UI 选择 "CAVE" 后的强制路由效果
测试 Coordinator.process_query(source="cave") 对各类查询的处理
"""
from pathlib import Path
from src.agents.coordinator import Coordinator

coordinator = Coordinator(project_root=Path("."))

# ── 测试用例 ──
TEST_CASES = [
    # (name, query, expected_behavior)
    ("AL→MB 通路数",  "AL脑区到MB脑区的神经通路有多少条",           "CAVE通路查询"),
    ("AL 脑区分布",   "AL脑区有多少突触",                           "CAVE分布查询"),
    ("MB→LO 通路",   "MB脑区到LO脑区的通路有多少",                    "CAVE通路查询"),
    ("connection 计数","connection表有多少条记录",                    "MySQL计数(CAVE模式不应处理)"),
    ("GABA 筛选",     "找出发射GABA的突触连接",                      "MySQL筛选(CAVE模式不应处理)"),
    ("简单脑区查询",   "查询AL脑区",                                  "CAVE分布查询"),
    ("递质分布",      "统计每种递质类型的神经元数量",                    "CAVE不适用"),
]

print("=" * 70)
print("NeuroSystem CAVE 强制路由测试 (source=cave)")
print("=" * 70)

for name, query, expected in TEST_CASES:
    print(f"\n{'─' * 60}")
    print(f"测试: {name}")
    print(f"输入: {query}")
    print(f"预期: {expected}")
    
    result = coordinator.process_query(
        query=query,
        session_id=f"test_cave_{name}",
        source="cave",
    )
    
    success = result.get("success", False)
    agent = result.get("agent_used", "unknown")
    response = result.get("response", "")
    
    # 摘要（截取关键信息）
    lines = response.split("\n")
    summary_lines = [l for l in lines[:10] if l.strip() and ("🧠" in l or "━" in l or "：" in l or "→" in l or "条" in l or "突触" in l or "源" in l or "目标" in l or "共享" in l or "估计" in l)]
    summary = " | ".join(summary_lines[:4]) if summary_lines else response[:120]
    
    status = "✅" if success else "❌"
    print(f"结果: {status} agent={agent}")
    print(f"摘要: {summary}")

print("\n" + "=" * 70)
print("测试完成")
