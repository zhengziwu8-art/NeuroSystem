"""
[fafbseg] FlyWire 连接组查询 + 3D Neuroglancer 链接
───────────────────────────────────────────────────
功能:
  使用 fafbseg 库查询 FlyWire 数据库中的神经元连接信息，
  并生成 Neuroglancer 3D 可视化链接。

依赖:
  pip install fafbseg

验证内容:
  1. fafbseg 导入 + 初始化
  2. flywire.get_connectivity() 查询连接
  3. flywire.encode_url() 生成 Neuroglancer 链接
  4. 手动过滤突触权重
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# ──────────── 硬编码的可用神经元 ID 列表（从 flywire_fafb_public 中实际查询得到） ────────────
KNOWN_NEURONS = [
    720575940630479697,   # 已验证：118 下游 / 80 上游
    720575940616174657,
    720575940630906435,
    720575940605102694,   # 用户之前用过
]


def test_fafbseg_import():
    """测试 fafbseg 能否正常导入"""
    print("=" * 60)
    print("[1/4] 测试 fafbseg 导入")
    print("=" * 60)
    try:
        import fafbseg
        from fafbseg import flywire
        print(f"  ✅ fafbseg 版本: {fafbseg.__version__ if hasattr(fafbseg, '__version__') else 'OK'}")
        return flywire
    except Exception as e:
        print(f"  ❌ 导入失败: {e}")
        print("  💡 请运行: pip install fafbseg")
        return None


def test_connectivity_query(flywire_module, neuron_id):
    """测试神经元连接查询"""
    print("=" * 60)
    print(f"[2/4] 查询神经元 {neuron_id} 的连接")
    print("=" * 60)
    try:
        partners = flywire_module.get_connectivity(neuron_id)
        print(f"  原始数据: {len(partners)} 行, 列: {list(partners.columns)}")

        # 手动过滤突触数量 ≥ 3
        partners = partners[partners['weight'] >= 3]
        print(f"  过滤后 (weight>=3): {len(partners)} 条有效连接")

        if len(partners) > 0:
            print(f"\n  前 3 条连接:")
            for i, row in partners.head(3).iterrows():
                partner_id = row.get('partner', row.get('post_pt_root_id', '?'))
                weight = row.get('weight', row.get('synapse_count', '?'))
                nt = row.get('nt_type', row.get('neurotransmitter', '?'))
                print(f"    [{i}] → 伙伴 {partner_id}, 突触数={weight}, 递质={nt}")

        return partners
    except Exception as e:
        print(f"  ❌ 查询失败: {e}")
        return None


def test_neuroglancer_link(flywire_module, neuron_id):
    """测试生成 Neuroglancer 3D 可视化链接"""
    print("=" * 60)
    print(f"[3/4] 生成 Neuroglancer 3D 可视化链接")
    print("=" * 60)
    try:
        # 方法 1: fafbseg 当前 API
        if hasattr(flywire_module, 'encode_url'):
            url = flywire_module.encode_url(segments=[neuron_id], open=False)
            print(f"  ✅ Neuroglancer 链接已生成")
            print(f"  🔗 {url}")
            print(f"  💡 浏览器打开即可查看 3D 神经元形态")
            return url

        # 方法 2: 用 flywire_service 的 Neuroglancer URL 生成
        from src.services.flywire_service import get_flywire_service
        srv = get_flywire_service()
        url = srv.get_neuroglancer_url([neuron_id])
        print(f"  ✅ 链接已生成 (flywire_service 备用方法)")
        print(f"  🔗 {url}")
        return url

    except Exception as e:
        print(f"  ❌ 生成失败: {e}")
        return None


def test_batch_neurons(flywire_module):
    """测试多个神经元并汇总统计"""
    print("=" * 60)
    print("[4/4] 批量测试多个神经元")
    print("=" * 60)
    for nid in KNOWN_NEURONS:
        try:
            partners = flywire_module.get_connectivity(nid)
            strong = partners[partners['weight'] >= 3] if 'weight' in partners.columns else partners
            print(f"  Neuroni {nid}: {len(partners)} 原始, {len(strong)} 有效连接")
        except Exception as e:
            print(f"  Neuroni {nid}: ❌ {str(e)[:60]}")


def run():
    """主入口"""
    print("\n🧠 fafbseg FlyWire 连接组查询验证")
    print("=" * 60)

    flywire_mod = test_fafbseg_import()
    if flywire_mod is None:
        return

    # 用第一个已知神经元测试
    test_id = KNOWN_NEURONS[0]
    test_connectivity_query(flywire_mod, test_id)
    test_neuroglancer_link(flywire_mod, test_id)
    test_batch_neurons(flywire_mod)

    print("\n" + "=" * 60)
    print("✅ fafbseg 验证完成")
    print("=" * 60)


if __name__ == "__main__":
    run()
