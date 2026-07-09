"""验证 CAVE 模式下所有可从 UI 发出的查询类型"""
from pathlib import Path
from src.agents.coordinator import Coordinator

c = Coordinator(project_root=Path("."))

# 手动测试问题清单 + 验证
MANUAL_TESTS = [
    # === 脑区分布 ===
    ("AL脑区的突触有多少", "单脑区计数"),
    ("AL脑区有多少突触", "同义表述"),
    ("查询AL脑区的突触分布", "分布查询"),
    
    # === 递质分布 ===
    ("AL脑区的神经递质分布", "递质全景"),
    ("AL脑区GABA递质占比多少", "单递质"),
    ("MB脑区的ACH递质有多少", "指定递质"),
    
    # === 神经元分类 ===
    ("神经元分类统计", "全分类"),
    ("有多少sensory神经元", "子类统计"),
    ("motor类型的神经元有几个", "子类2"),
    
    # === 脑区通路 ===
    ("AL到MB脑区的通路数", "通路查询"),
]

print("CAVE UI 模式验证 (source=cave)")
print("=" * 60)
ok = 0
fail = 0

for query, desc in MANUAL_TESTS:
    r = c.process_query(query=query, session_id=f"ui_{desc}", source="cave")
    s = "OK" if r.get("success") else "FAIL"
    resp = r.get("response","")[:80].replace("\n"," | ")
    print(f"  [{s}] {desc}: {query}")
    if s == "OK":
        ok += 1
    else:
        fail += 1
        print(f"    -> {resp}")

print(f"\n{ok}/{ok+fail} passed")
