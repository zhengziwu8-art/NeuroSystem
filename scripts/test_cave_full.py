"""
CAVE API 全能力测试 — 验证所有适合 NeuroSystem 的 CAVE 查询类型
"""
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agents.coordinator import Coordinator
from src.services.flywire_service import get_flywire_service

c = Coordinator(project_root=Path("."))
srv = get_flywire_service()

TESTS = [
    # === 脑区通路类 ===
    ("AL通路", "AL脑区到MB脑区的通路数", "cave"),
    ("AL分布", "AL脑区有多少突触", "cave"),
    ("MB通路", "MB到LO的通路", "cave"),
    
    # === 递质分布类 ===
    ("AL-GABA", "AL脑区的GABA递质占比", "cave"),
    ("AL递质", "AL脑区的神经递质分布", "cave"),
    ("MB-ACH", "MB脑区的ACH递质突触有多少", "cave"),
    
    # === 神经元分类类 ===
    ("分类统计", "神经元分类统计", "cave"),
    ("sensory", "有多少sensory神经元", "cave"),
    ("motor", "motor神经元有多少个", "cave"),
    
    # === 神经元连接类 ===
    ("下游连接", "查询神经元720575940630479697的下游连接", "auto"),
    ("上游连接", "查询神经元720575940630479697的上游连接", "auto"),
    
    # === MySQL对比（CAVE模式不适用）===
    ("MySQL计数", "connection表有多少条记录", "cave"),
]

print("=" * 70)
print("NeuroSystem CAVE API 全能力测试")
print("=" * 70)

passed = 0
failed = 0

for name, query, source in TESTS:
    print(f"\n{'─' * 60}")
    print(f"测试: {name}")
    print(f"查询: {query}  | source={source}")
    
    result = c.process_query(query=query, session_id=f"test_{name}", source=source)
    success = result.get("success", False)
    agent = result.get("agent_used", "?")
    response = result.get("response", "")
    
    # 提取关键信息
    key_info = []
    for line in response.split("\n"):
        line = line.strip()
        if any(w in line for w in ["突触", "神经元", "脑区", "递质", "分类", "占比", "统计", "GABA", "ACH"]):
            if len(line) > 10:
                key_info.append(line[:100])
    
    summary = " | ".join(key_info[:3]) if key_info else response[:120]
    
    status = "OK" if success else "FAIL"
    if success:
        passed += 1
    else:
        failed += 1
    print(f"  结果: {status} agent={agent}")
    print(f"  {summary}")

print("\n" + "=" * 70)
print("测试完成")
print(f"通过: {passed}  失败: {failed}  总计: {passed + failed}")
raise SystemExit(0 if failed == 0 else 1)
