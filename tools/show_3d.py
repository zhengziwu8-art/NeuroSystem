"""
[show_3d.py] 3D 可视化生成器 — 运行后生成 HTML 文件，用浏览器打开即可查看

用法:
  python tools/show_3d.py                    # 默认生成神经电路图（3 个神经元）
  python tools/show_3d.py neuron             # 单个神经元 3D 形态
  python tools/show_3d.py circuit            # 神经电路图
  python tools/show_3d.py synapse            # 神经元 + 突触
  python tools/show_3d.py skeleton           # 神经元骨架
  python tools/show_3d.py all                # 全部生成

输出位置: data/visualizations/ 目录下，双击 .html 文件在浏览器查看
"""
import sys
import webbrowser
from pathlib import Path

# 确保能找到项目模块
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.services.visualization_3d import Visualization3DService


# 常用神经元 ID（来自 FlyWire 数据集）
NEURON_IDS = [
    720575940613865000,
    720575940620690000,
    720575940610000000,
]


def open_html(path: str):
    """尝试在浏览器中打开 HTML 文件"""
    full_path = Path(path).resolve()
    print(f"  📂 文件位置: {full_path}")
    try:
        webbrowser.open(full_path.as_uri())
        print(f"  🌐 已在浏览器中打开")
    except Exception:
        print(f"  💡 请手动双击文件在浏览器中打开")


def generate_neuron(vis: Visualization3DService):
    """生成单个神经元 3D 形态"""
    print("\n" + "=" * 60)
    print("  🧬 单个神经元 3D 形态")
    print("=" * 60)
    result = vis.visualize_neuron_mesh(neuron_id=NEURON_IDS[0])
    if result.get("status") == "success":
        print("  ✅ 生成成功")
        open_html(result["html_path"])
    else:
        print(f"  ❌ 失败: {result.get('error', '未知错误')}")
    return result


def generate_circuit(vis: Visualization3DService):
    """生成神经电路图"""
    print("\n" + "=" * 60)
    print("  🔗 神经电路图")
    print("=" * 60)
    result = vis.visualize_neural_circuit(neuron_ids=NEURON_IDS)
    if result.get("status") == "success":
        print("  ✅ 生成成功")
        print(f"  🧠 神经元数量: {result.get('neuron_count', len(NEURON_IDS))}")
        open_html(result["html_path"])
    else:
        print(f"  ❌ 失败: {result.get('error', '未知错误')}")
    return result


def generate_synapse(vis: Visualization3DService):
    """生成神经元 + 突触可视化"""
    print("\n" + "=" * 60)
    print("  🔬 神经元 + 突触连接")
    print("=" * 60)
    result = vis.visualize_neuron_with_synapses(neuron_id=NEURON_IDS[0])
    if result.get("status") == "success":
        print("  ✅ 生成成功")
        open_html(result["html_path"])
    else:
        print(f"  ❌ 失败: {result.get('error', '未知错误')}")
    return result


def generate_skeleton(vis: Visualization3DService):
    """生成神经元骨架"""
    print("\n" + "=" * 60)
    print("  🦴 神经元骨架")
    print("=" * 60)
    result = vis.create_skeleton_visualization(neuron_id=NEURON_IDS[0])
    if result.get("status") == "success":
        print("  ✅ 生成成功")
        open_html(result["html_path"])
    else:
        print(f"  ❌ 失败: {result.get('error', '未知错误')}")
    return result


def main():
    import argparse

    parser = argparse.ArgumentParser(description="NeuroSystem 3D 可视化生成器")
    parser.add_argument("mode", nargs="?", default="circuit",
                        choices=["neuron", "circuit", "synapse", "skeleton", "all"],
                        help="可视化模式（默认: circuit）")
    args = parser.parse_args()

    print()
    print("╔════════════════════════════════════════════════╗")
    print("║     NeuroSystem 3D 可视化生成器               ║")
    print("╚════════════════════════════════════════════════╝")
    print("  正在初始化 3D 可视化服务...")

    vis = Visualization3DService()

    if args.mode == "neuron":
        generate_neuron(vis)
    elif args.mode == "circuit":
        generate_circuit(vis)
    elif args.mode == "synapse":
        generate_synapse(vis)
    elif args.mode == "skeleton":
        generate_skeleton(vis)
    elif args.mode == "all":
        generate_neuron(vis)
        generate_circuit(vis)
        generate_synapse(vis)
        generate_skeleton(vis)

    print()
    print("=" * 60)
    print("  所有文件位于: data/visualizations/")
    print("  双击 .html 文件即可在浏览器中查看")
    print("=" * 60)


if __name__ == "__main__":
    main()
