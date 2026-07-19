"""单独测试 CAVE neuropil 通路查询"""
from src.services.flywire_service import get_flywire_service

srv = get_flywire_service()

# 测试 1: 单脑区分布
print("=== 测试 1: AL 脑区分布 ===")
r = srv.query_neuropil_pathway("AL")
print(f"  success={r.get('success')}")
if r["success"]:
    print(f"  synapses: {r['synapse_count']}")
    if "distribution" in r:
        for k,v in list(r["distribution"].items())[:5]:
            print(f"    -> {k}: {v}")

# 测试 2: 跨脑区通路
print("\n=== 测试 2: AL -> MB 通路 ===")
r = srv.query_neuropil_pathway("AL", "MB")
print(f"  success={r.get('success')}")
if r["success"]:
    print(f"  AL->MB: {r['synapse_count']} / total AL: {r['total_in_source']}")

print("\nDone")
