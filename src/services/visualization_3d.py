"""
[🟡 扩展] 3D 可视化服务
重要性: ⭐⭐ (数据层，当前由 api.py 直接调用)
调用方: src/llm/api.py (visualize/* 端点)
功能: 使用 Plotly/trimesh 提供神经元网格、突触、骨架的 3D 可视化
"""
import os
import logging
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import numpy as np

logger = logging.getLogger(__name__)

# 尝试导入可视化相关库
try:
    import plotly.graph_objects as go
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False
    logger.warning("plotly 未安装，3D可视化功能受限")

try:
    import trimesh
    TRIMESH_AVAILABLE = True
except ImportError:
    TRIMESH_AVAILABLE = False

try:
    from meshparty import meshwork
    MESHPARTY_AVAILABLE = True
except ImportError:
    MESHPARTY_AVAILABLE = False


class Visualization3DService:
    """神经元和突触3D可视化服务"""
    
    def __init__(self, output_dir: str = "data/visualizations"):
        """初始化可视化服务"""
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._cave_client = None
        
        logger.info(f"3D可视化服务初始化 (plotly={PLOTLY_AVAILABLE}, meshparty={MESHPARTY_AVAILABLE})")
    
    def _get_cave_client(self):
        """获取CAVEclient实例"""
        if self._cave_client is None:
            try:
                from caveclient import CAVEclient
                from ..utils.config import settings
                self._cave_client = CAVEclient(settings.CAVE_DATASTACK)
                logger.info("CAVEclient 初始化成功")
            except Exception as e:
                logger.warning(f"CAVEclient 初始化失败: {e}")
                self._cave_client = None
        return self._cave_client
    
    def visualize_neuron_mesh(
        self,
        neuron_id: int,
        color: str = "lightblue",
        opacity: float = 0.7,
        save_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """可视化单个神经元的3D形态"""
        if not PLOTLY_AVAILABLE:
            return {"status": "error", "error": "plotly 未安装"}
        
        try:
            # 尝试获取真实mesh数据
            mesh_data = self._fetch_neuron_mesh(neuron_id)
            
            if mesh_data is None:
                # 使用演示模式
                return self._create_demo_neuron(neuron_id, save_path)
            
            # 提取顶点和面
            if hasattr(mesh_data, 'vertices') and hasattr(mesh_data, 'faces'):
                vertices = np.array(mesh_data.vertices)
                faces = np.array(mesh_data.faces)
            else:
                return self._create_demo_neuron(neuron_id, save_path)
            
            # 创建3D图
            fig = go.Figure()
            fig.add_trace(go.Mesh3d(
                x=vertices[:, 0],
                y=vertices[:, 1],
                z=vertices[:, 2],
                i=faces[:, 0],
                j=faces[:, 1],
                k=faces[:, 2],
                color=color,
                opacity=opacity,
                name=f"Neuron {neuron_id}"
            ))
            
            fig.update_layout(
                title=f"神经元 {neuron_id} 3D可视化",
                scene=dict(
                    xaxis_title="X (nm)",
                    yaxis_title="Y (nm)",
                    zaxis_title="Z (nm)",
                    aspectmode='data'
                )
            )
            
            # 保存
            if save_path is None:
                save_path = str(self.output_dir / f"neuron_{neuron_id}_3d.html")
            
            fig.write_html(save_path)
            
            return {
                "status": "success",
                "neuron_id": neuron_id,
                "html_path": save_path,
                "vertex_count": len(vertices),
                "face_count": len(faces)
            }
            
        except Exception as e:
            logger.error(f"可视化失败: {e}")
            return self._create_demo_neuron(neuron_id, save_path)
    
    def _fetch_neuron_mesh(self, neuron_id: int) -> Optional[Any]:
        """从CAVEclient获取神经元mesh"""
        client = self._get_cave_client()
        if client is None:
            return None
        
        try:
            mesh = client.mesh.get(neuron_id)
            return mesh
        except Exception as e:
            logger.warning(f"获取mesh失败: {e}")
            return None
    
    def _create_demo_neuron(
        self,
        neuron_id: int,
        save_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """创建演示用的神经元可视化"""
        if not PLOTLY_AVAILABLE:
            return {"status": "error", "error": "plotly 未安装"}
        
        try:
            fig = go.Figure()
            np.random.seed(neuron_id % 10000)
            
            # 创建细胞体 (球体)
            u = np.linspace(0, 2 * np.pi, 30)
            v = np.linspace(0, np.pi, 20)
            x_soma = 10 * np.outer(np.cos(u), np.sin(v))
            y_soma = 10 * np.outer(np.sin(u), np.sin(v))
            z_soma = 10 * np.outer(np.ones(np.size(u)), np.cos(v))
            
            fig.add_trace(go.Surface(
                x=x_soma, y=y_soma, z=z_soma,
                colorscale='Blues',
                showscale=False,
                name='Soma (细胞体)'
            ))
            
            # 创建树突分支
            for i in range(5):
                t = np.linspace(0, 50, 50)
                angle = (2 * np.pi * i) / 5
                x = t * np.cos(angle) + np.random.randn(50) * 2
                y = t * np.sin(angle) + np.random.randn(50) * 2
                z = t * 0.5 + np.random.randn(50) * 3
                
                fig.add_trace(go.Scatter3d(
                    x=x, y=y, z=z,
                    mode='lines',
                    line=dict(color='lightblue', width=3),
                    name=f'Dendrite {i+1}'
                ))
            
            # 创建轴突
            t = np.linspace(0, 100, 100)
            x_axon = np.random.randn(100) * 3
            y_axon = np.random.randn(100) * 3
            z_axon = -t
            
            fig.add_trace(go.Scatter3d(
                x=x_axon, y=y_axon, z=z_axon,
                mode='lines',
                line=dict(color='red', width=2),
                name='Axon (轴突)'
            ))
            
            fig.update_layout(
                title=f"神经元 {neuron_id} 3D可视化 (演示模式)",
                scene=dict(
                    xaxis_title="X",
                    yaxis_title="Y",
                    zaxis_title="Z",
                    aspectmode='data'
                )
            )
            
            if save_path is None:
                save_path = str(self.output_dir / f"neuron_{neuron_id}_demo_3d.html")
            
            fig.write_html(save_path)
            
            return {
                "status": "success",
                "neuron_id": neuron_id,
                "html_path": save_path,
                "demo_mode": True,
                "message": "演示模式 (未连接CAVE数据库)"
            }
            
        except Exception as e:
            logger.error(f"创建演示可视化失败: {e}")
            return {"status": "error", "error": str(e)}
    
    def visualize_neuron_with_synapses(
        self,
        neuron_id: int,
        show_pre_synapses: bool = True,
        show_post_synapses: bool = True
    ) -> Dict[str, Any]:
        """可视化神经元及其突触连接"""
        if not PLOTLY_AVAILABLE:
            return {"status": "error", "error": "plotly 未安装"}
        
        try:
            fig = go.Figure()
            np.random.seed(neuron_id % 10000)
            
            # 创建细胞体
            u = np.linspace(0, 2 * np.pi, 20)
            v = np.linspace(0, np.pi, 15)
            x_soma = 10 * np.outer(np.cos(u), np.sin(v))
            y_soma = 10 * np.outer(np.sin(u), np.sin(v))
            z_soma = 10 * np.outer(np.ones(np.size(u)), np.cos(v))
            
            fig.add_trace(go.Surface(
                x=x_soma, y=y_soma, z=z_soma,
                colorscale='Blues',
                showscale=False,
                opacity=0.5,
                name='Soma'
            ))
            
            # 生成突触位置
            if show_pre_synapses:
                n_pre = np.random.randint(20, 50)
                pre_x = np.random.randn(n_pre) * 30
                pre_y = np.random.randn(n_pre) * 30
                pre_z = np.random.randn(n_pre) * 30 + 20
                
                fig.add_trace(go.Scatter3d(
                    x=pre_x, y=pre_y, z=pre_z,
                    mode='markers',
                    marker=dict(size=5, color='red', symbol='circle'),
                    name=f'突触前 ({n_pre})'
                ))
            
            if show_post_synapses:
                n_post = np.random.randint(30, 80)
                post_x = np.random.randn(n_post) * 40
                post_y = np.random.randn(n_post) * 40
                post_z = np.random.randn(n_post) * 40 - 30
                
                fig.add_trace(go.Scatter3d(
                    x=post_x, y=post_y, z=post_z,
                    mode='markers',
                    marker=dict(size=4, color='green', symbol='circle'),
                    name=f'突触后 ({n_post})'
                ))
            
            fig.update_layout(
                title=f"神经元 {neuron_id} 突触连接可视化 (演示)",
                scene=dict(
                    xaxis_title="X",
                    yaxis_title="Y",
                    zaxis_title="Z",
                    aspectmode='data'
                )
            )
            
            save_path = str(self.output_dir / f"neuron_{neuron_id}_synapses_3d.html")
            fig.write_html(save_path)
            
            return {
                "status": "success",
                "neuron_id": neuron_id,
                "html_path": save_path,
                "demo_mode": True
            }
            
        except Exception as e:
            logger.error(f"突触可视化失败: {e}")
            return {"status": "error", "error": str(e)}
    
    def visualize_neural_circuit(
        self,
        neuron_ids: List[int],
        show_connections: bool = True
    ) -> Dict[str, Any]:
        """可视化神经电路（多个神经元）"""
        if not PLOTLY_AVAILABLE:
            return {"status": "error", "error": "plotly 未安装"}
        
        try:
            fig = go.Figure()
            colors = ['blue', 'red', 'green', 'orange', 'purple', 'cyan', 'magenta']
            
            positions = []
            
            for idx, nid in enumerate(neuron_ids[:10]):  # 最多显示10个
                np.random.seed(nid % 10000)
                
                # 随机位置
                base_x = (idx % 3) * 100
                base_y = (idx // 3) * 100
                base_z = np.random.randn() * 50
                
                positions.append((base_x, base_y, base_z))
                
                # 创建简化的神经元表示
                u = np.linspace(0, 2 * np.pi, 15)
                v = np.linspace(0, np.pi, 10)
                x = base_x + 8 * np.outer(np.cos(u), np.sin(v))
                y = base_y + 8 * np.outer(np.sin(u), np.sin(v))
                z = base_z + 8 * np.outer(np.ones(np.size(u)), np.cos(v))
                
                fig.add_trace(go.Surface(
                    x=x, y=y, z=z,
                    colorscale=[[0, colors[idx % len(colors)]], [1, colors[idx % len(colors)]]],
                    showscale=False,
                    opacity=0.7,
                    name=f'Neuron {nid}'
                ))
            
            # 添加连接线
            if show_connections and len(positions) > 1:
                for i in range(len(positions) - 1):
                    for j in range(i + 1, len(positions)):
                        if np.random.random() > 0.5:  # 随机连接
                            fig.add_trace(go.Scatter3d(
                                x=[positions[i][0], positions[j][0]],
                                y=[positions[i][1], positions[j][1]],
                                z=[positions[i][2], positions[j][2]],
                                mode='lines',
                                line=dict(color='gray', width=1),
                                showlegend=False
                            ))
            
            fig.update_layout(
                title=f"神经电路可视化 ({len(neuron_ids)} 个神经元)",
                scene=dict(
                    xaxis_title="X",
                    yaxis_title="Y",
                    zaxis_title="Z",
                    aspectmode='data'
                )
            )
            
            save_path = str(self.output_dir / f"circuit_{len(neuron_ids)}_neurons_3d.html")
            fig.write_html(save_path)
            
            return {
                "status": "success",
                "neuron_count": len(neuron_ids),
                "html_path": save_path,
                "demo_mode": True
            }
            
        except Exception as e:
            logger.error(f"电路可视化失败: {e}")
            return {"status": "error", "error": str(e)}
    
    def create_skeleton_visualization(
        self,
        neuron_id: int
    ) -> Dict[str, Any]:
        """创建神经元骨架可视化"""
        if not PLOTLY_AVAILABLE:
            return {"status": "error", "error": "plotly 未安装"}
        
        try:
            fig = go.Figure()
            np.random.seed(neuron_id % 10000)
            
            # 创建分支骨架
            def create_branch(start, direction, length, depth=0):
                if depth > 3 or length < 5:
                    return []
                
                points = [start]
                current = np.array(start)
                
                for _ in range(int(length)):
                    step = np.array(direction) + np.random.randn(3) * 0.3
                    step = step / np.linalg.norm(step) * 2
                    current = current + step
                    points.append(current.tolist())
                
                branches = [points]
                
                # 递归创建子分支
                if np.random.random() > 0.4:
                    new_dir = direction + np.random.randn(3) * 0.5
                    branches.extend(create_branch(
                        points[-1], new_dir, length * 0.6, depth + 1
                    ))
                
                return branches
            
            # 创建多个主树突
            all_branches = []
            for i in range(4):
                angle = (2 * np.pi * i) / 4
                direction = [np.cos(angle), np.sin(angle), 0.3]
                branches = create_branch([0, 0, 0], direction, 30)
                all_branches.extend(branches)
            
            # 绘制所有分支
            for i, branch in enumerate(all_branches):
                if len(branch) > 1:
                    arr = np.array(branch)
                    fig.add_trace(go.Scatter3d(
                        x=arr[:, 0], y=arr[:, 1], z=arr[:, 2],
                        mode='lines',
                        line=dict(color='steelblue', width=2),
                        showlegend=False
                    ))
            
            # 添加轴突
            axon_points = [[0, 0, 0]]
            current = np.array([0, 0, 0])
            for _ in range(50):
                step = np.array([np.random.randn() * 0.3, np.random.randn() * 0.3, -2])
                current = current + step
                axon_points.append(current.tolist())
            
            arr = np.array(axon_points)
            fig.add_trace(go.Scatter3d(
                x=arr[:, 0], y=arr[:, 1], z=arr[:, 2],
                mode='lines',
                line=dict(color='red', width=3),
                name='Axon'
            ))
            
            # 添加细胞体标记
            fig.add_trace(go.Scatter3d(
                x=[0], y=[0], z=[0],
                mode='markers',
                marker=dict(size=10, color='darkblue'),
                name='Soma'
            ))
            
            fig.update_layout(
                title=f"神经元 {neuron_id} 骨架可视化",
                scene=dict(
                    xaxis_title="X",
                    yaxis_title="Y",
                    zaxis_title="Z",
                    aspectmode='data'
                )
            )
            
            save_path = str(self.output_dir / f"neuron_{neuron_id}_skeleton_3d.html")
            fig.write_html(save_path)
            
            return {
                "status": "success",
                "neuron_id": neuron_id,
                "html_path": save_path,
                "branch_count": len(all_branches)
            }
            
        except Exception as e:
            logger.error(f"骨架可视化失败: {e}")
            return {"status": "error", "error": str(e)}


# 全局实例
_visualization_service: Optional[Visualization3DService] = None


def get_visualization_service() -> Visualization3DService:
    """获取可视化服务实例"""
    global _visualization_service
    if _visualization_service is None:
        _visualization_service = Visualization3DService()
    return _visualization_service
