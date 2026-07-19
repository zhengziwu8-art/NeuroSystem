"""快速验证修复后的 NT 分布和分类统计"""
from src.services.flywire_service import get_flywire_service
s = get_flywire_service()

print("=== AL 递质分布 ===\n")
r1 = s.query_neuropil_nt_distribution("AL")
if r1["success"]:
    for k, v in sorted(r1["nt_distribution"].items(), key=lambda x: -x[1]["count"]):
        print(f"  {k}: {v['count']} ({v['pct']}%)")

print("\n=== 神经元分类统计 ===\n")
r2 = s.query_annotation_stats(None)
if r2["success"]:
    print(f"  annotations: {r2['total_annotations']}")
    print(f"  neurons: {r2['unique_neurons']}")
    for sys_name, info in sorted(r2["by_system"].items()):
        print(f"  [{sys_name}] {info['count']} 条")
        for cat, cnt in sorted(info["top_categories"].items(), key=lambda x: -x[1])[:3]:
            print(f"    {cat}: {cnt}")

print("\nDone")
