"""快速验证 FlyWire 连接"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.services.flywire_service import get_flywire_service

srv = get_flywire_service()
print(f"Datastack: {srv.datastack}")

# 测试下游查询
neuron_id = 720575940630479697
print(f"\n查询神经元 {neuron_id} 的下游连接...")
partners = srv.get_downstream_partners(neuron_id, threshold=1)
assert all(p.partner_id not in {0, neuron_id} for p in partners)
print(f"下游连接数: {len(partners)}")
if partners:
    for i, p in enumerate(partners[:3]):
        print(f"  [{i}] id={p.partner_id}, syn={p.synapse_count}, nt={p.nt_type}, score={p.avg_score:.2f}")

# 测试上游查询
print(f"\n查询神经元 {neuron_id} 的上游连接...")
upstream = srv.get_upstream_partners(neuron_id, threshold=1)
assert all(p.partner_id not in {0, neuron_id} for p in upstream)
print(f"上游连接数: {len(upstream)}")
if upstream:
    for i, p in enumerate(upstream[:3]):
        print(f"  [{i}] id={p.partner_id}, syn={p.synapse_count}, nt={p.nt_type}")

# 测试位置查询
loc = srv.get_neuron_location(neuron_id)
if loc:
    print(f"\n位置: ({loc.x:.0f}, {loc.y:.0f}, {loc.z:.0f})")

# 直接测试 CAVEclient 原始查询
from caveclient import CAVEclient
c = CAVEclient("flywire_fafb_public")
tbl = c.materialize.query_table("synapses_nt_v1", limit=3)
print(f"\n原始查询测试: synapses_nt_v1 返回 {len(tbl)} 行")
print(f"列: {list(tbl.columns)}")

tbl2 = c.materialize.query_table("neuron_information_v2", limit=3)
print(f"neuron_information_v2 返回 {len(tbl2)} 行")
print(f"列: {list(tbl2.columns)}")

print("\n✅ FlyWire 链路验证完成")
