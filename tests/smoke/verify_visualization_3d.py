"""
[verify_visualization_3d.py] 3D 可视化服务冒烟测试

功能:
  验证 Visualization3DService 能否正常初始化，以及四种可视化方法
  能否在演示模式下生成 HTML 文件。**不依赖 CAVEclient/FlyWire**，
  仅验证 Plotly 本地渲染框架。

输入:
  无（自动使用演示数据）

输出:
  - Visualization3DService instance: True / False
  - visualize_neuron_mesh:      {status, html_path}
  - visualize_neural_circuit:   {status, html_path}
  - visualize_neuron_with_synapses: {status, html_path}
  - create_skeleton_visualization:  {status, html_path}

依赖:
  - plotly（必需）
  - src.services.visualization_3d

典型失败原因:
  - plotly 未安装
  - 输出目录 data/visualizations/ 不可写
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.services.visualization_3d import Visualization3DService, get_visualization_service


def run():
    # 1. 检查服务实例化
    vis = get_visualization_service()
    ok = isinstance(vis, Visualization3DService)
    print("Visualization3DService instance:", ok)
    if not ok:
        print("FAIL: 无法初始化 Visualization3DService")
        return

    # 2. 测试单个神经元网格（演示模式）
    result = vis.visualize_neuron_mesh(neuron_id=720575940613865000)
    print("visualize_neuron_mesh:")
    print(f"  status: {result.get('status')}")
    print(f"  html_path: {result.get('html_path', 'N/A')}")
    if result.get("status") != "success":
        print(f"  error: {result.get('error', 'unknown')}")

    # 3. 测试神经电路可视化（演示模式）
    result = vis.visualize_neural_circuit(
        neuron_ids=[720575940613865000, 720575940620690000, 720575940610000000]
    )
    print("visualize_neural_circuit:")
    print(f"  status: {result.get('status')}")
    print(f"  html_path: {result.get('html_path', 'N/A')}")
    if result.get("status") != "success":
        print(f"  error: {result.get('error', 'unknown')}")

    # 4. 测试神经元+突触可视化
    result = vis.visualize_neuron_with_synapses(neuron_id=720575940613865000)
    print("visualize_neuron_with_synapses:")
    print(f"  status: {result.get('status')}")
    print(f"  html_path: {result.get('html_path', 'N/A')}")
    if result.get("status") != "success":
        print(f"  error: {result.get('error', 'unknown')}")

    # 5. 测试骨架可视化
    result = vis.create_skeleton_visualization(neuron_id=720575940613865000)
    print("create_skeleton_visualization:")
    print(f"  status: {result.get('status')}")
    print(f"  html_path: {result.get('html_path', 'N/A')}")
    if result.get("status") != "success":
        print(f"  error: {result.get('error', 'unknown')}")

    print("\n✅ 3D 可视化冒烟测试完成")


if __name__ == "__main__":
    run()
