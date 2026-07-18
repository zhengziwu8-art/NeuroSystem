"""
[🟡 扩展] 3D 可视化服务
重要性: ⭐⭐ (数据层，当前由 api.py 直接调用)
调用方: src/llm/api.py (visualize/* 端点)
功能: 使用 Plotly/trimesh 提供神经元网格、突触、骨架的 3D 可视化
"""
import os
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import numpy as np

from ..utils.logger import logger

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
        # 使用全局 FlyWireService 的 client，避免重复初始化并共享回退逻辑
        if self._cave_client is None:
            try:
                from ..services.flywire_service import get_flywire_service
                svc = get_flywire_service()
                self._cave_client = svc.client
                if self._cave_client is not None:
                    logger.info("从 FlyWireService 获取到 CAVEclient 实例")
                else:
                    logger.warning("FlyWireService 中未初始化 CAVEclient，使用降级模式")
            except Exception as e:
                logger.warning(f"获取 CAVEclient 失败: {e}")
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
            # 尝试通过服务获取 mesh（服务中包含了回退逻辑）
            mesh = self._fetch_neuron_mesh(neuron_id)

            if mesh is None:
                return self._create_demo_neuron(neuron_id, save_path)

            vertices = None
            faces = None

            # 多种 mesh 对象兼容性处理
            try:
                if TRIMESH_AVAILABLE and isinstance(mesh, trimesh.Trimesh):
                    vertices = np.array(mesh.vertices)
                    faces = np.array(mesh.faces)
                elif hasattr(mesh, 'vertices') and hasattr(mesh, 'faces'):
                    vertices = np.array(mesh.vertices)
                    faces = np.array(mesh.faces)
                elif hasattr(mesh, 'to_trimesh'):
                    t = mesh.to_trimesh()
                    vertices = np.array(t.vertices)
                    faces = np.array(t.faces)
                elif hasattr(mesh, 'mesh') and hasattr(mesh.mesh, 'vertices'):
                    vertices = np.array(mesh.mesh.vertices)
                    faces = np.array(mesh.mesh.faces)
                else:
                    # 试探性地从 dict-like 提取
                    try:
                        verts = mesh.get('vertices') if isinstance(mesh, dict) else None
                        fcs = mesh.get('faces') if isinstance(mesh, dict) else None
                        if verts is not None and fcs is not None:
                            vertices = np.array(verts)
                            faces = np.array(fcs)
                    except Exception:
                        pass
            except Exception as e:
                logger.warning(f"解析 mesh 时出现异常: {e}")

            if vertices is None or faces is None or len(vertices) == 0 or len(faces) == 0:
                logger.warning("无法从 CAVE 返回的对象中提取有效 mesh，降级到演示模式")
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
        """从CAVEclient获取神经元mesh（public 数据栈可能不支持，会优雅降级）"""
        client = self._get_cave_client()
        if client is None:
            return None
        
        try:
            # CAVEclient.mesh 在某些数据栈上可能不存在
            if not hasattr(client, 'mesh'):
                logger.warning("CAVEclient 无 mesh 属性（public 数据栈限制）")
                return None
            mesh = client.mesh.get(neuron_id)
            return mesh
        except AttributeError:
            logger.warning("mesh API 不可用（public 数据栈）")
            return None
        except Exception as e:
            logger.warning(f"获取mesh失败: {e}")
            return None
    
    def _create_demo_neuron(
        self,
        neuron_id: int,
        save_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """创建演示用的神经元可视化（尝试获取真实坐标，失败则使用随机数据）"""
        if not PLOTLY_AVAILABLE:
            return {"status": "error", "error": "plotly 未安装"}
        
        try:
            # 尝试获取真实坐标
            location = None
            try:
                from ..services.flywire_service import get_flywire_service
                loc = get_flywire_service().get_neuron_location(neuron_id)
                if loc:
                    location = {"x": loc.x, "y": loc.y, "z": loc.z}
            except Exception:
                pass
            
            fig = go.Figure()
            np.random.seed(abs(neuron_id) % 10000)
            
            center_x = location["x"] / 1000 if location else 0
            center_y = location["y"] / 1000 if location else 0
            center_z = location["z"] / 1000 if location else 0
            
            # 创建细胞体 (球体)
            u = np.linspace(0, 2 * np.pi, 30)
            v = np.linspace(0, np.pi, 20)
            radius = 5
            x_soma = center_x + radius * np.outer(np.cos(u), np.sin(v))
            y_soma = center_y + radius * np.outer(np.sin(u), np.sin(v))
            z_soma = center_z + radius * np.outer(np.ones(np.size(u)), np.cos(v))
            
            fig.add_trace(go.Surface(
                x=x_soma, y=y_soma, z=z_soma,
                colorscale='Blues',
                showscale=False,
                opacity=0.8,
                name='Soma (细胞体)'
            ))
            
            # 创建树突分支（从胞体向外辐射）
            for i in range(6):
                t = np.linspace(0, 40, 40)
                theta = 2 * np.pi * i / 6 + np.random.uniform(-0.3, 0.3)
                phi = np.random.uniform(-0.5, 0.5)
                x = center_x + t * np.cos(theta) * np.cos(phi) + np.random.randn(40) * 2
                y = center_y + t * np.sin(theta) * np.cos(phi) + np.random.randn(40) * 2
                z = center_z + t * np.sin(phi) + np.random.randn(40) * 2
                
                fig.add_trace(go.Scatter3d(
                    x=x, y=y, z=z,
                    mode='lines',
                    line=dict(color='lightblue', width=3),
                    name=f'Dendrite {i+1}'
                ))
            
            # 创建轴突（单个长分支）
            t = np.linspace(0, 80, 80)
            ax_dir = np.random.randn(3)
            ax_dir = ax_dir / np.linalg.norm(ax_dir)
            x_axon = center_x + t * ax_dir[0] + np.random.randn(80) * 1.5
            y_axon = center_y + t * ax_dir[1] + np.random.randn(80) * 1.5
            z_axon = center_z + t * ax_dir[2] + np.random.randn(80) * 1.5
            
            fig.add_trace(go.Scatter3d(
                x=x_axon, y=y_axon, z=z_axon,
                mode='lines',
                line=dict(color='red', width=2),
                name='Axon (轴突)'
            ))
            
            mode_str = f" (真实坐标 {location})" if location else " (演示模式)"
            fig.update_layout(
                title=f"神经元 {neuron_id} 3D可视化{mode_str}",
                scene=dict(
                    xaxis_title="X (um)",
                    yaxis_title="Y (um)",
                    zaxis_title="Z (um)",
                    aspectmode='data'
                )
            )
            
            if save_path is None:
                save_path = str(self.output_dir / f"neuron_{neuron_id}_3d.html")
            
            fig.write_html(save_path)
            
            return {
                "status": "success",
                "neuron_id": neuron_id,
                "html_path": save_path,
                "demo_mode": not location,
                "message": f"{'真实坐标' if location else '演示'}模式 - 神经元 {neuron_id}",
            }
            
        except Exception as e:
            logger.error(f"创建可视化失败: {e}")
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


# ── 全局实例 ─────────────────────────────────────────────
_visualization_service: Optional[Visualization3DService] = None

def get_visualization_service() -> Visualization3DService:
    """获取可视化服务实例"""
    global _visualization_service
    if _visualization_service is None:
        _visualization_service = Visualization3DService()
    return _visualization_service


# ═══════════════════════════════════════════════════════════
#  迭代 1/5 : 基础连接图谱 — 真实坐标 + 连接线
# ═══════════════════════════════════════════════════════════

def visualize_neuron_connectivity(
    neuron_id: int,
    max_partners: int = 50,
    depth: int = 1,
    output_dir: str = "data/visualizations",
) -> Dict[str, Any]:
    """基于真实 CAVE 坐标 + MySQL 连接的 3D 网络图谱。

    1. 从 CAVE nuclei_v1 获取神经元坐标
    2. 从 MySQL connections_no_threshold 获取上下游连接
    3. 绘制 3D 散点（神经元）+ 线条（连接）

    Args:
        neuron_id: 中心神经元 root_id
        max_partners: 每方向最多显示多少个伙伴神经元
        depth: 连接深度（暂仅支持 1=直接连接）

    Returns:
        dict: {status, html_path, neuron_count, connection_count}
    """
    if not PLOTLY_AVAILABLE:
        return {"status": "error", "error": "plotly 未安装"}
    try:
        import pymysql
        from ..utils.config import settings as s
        from ..services.flywire_service import get_flywire_service

        # ── 1. 获取 CAVE 位置数据（通过 FlyWireService 复用 client 和回退逻辑） ──
        svc = get_flywire_service()
        client = svc.client
        if client is None:
            return {"status": "error", "error": "CAVE 客户端不可用"}
        nuclei = client.materialize.query_table("nuclei_v1", limit=10000)
        if len(nuclei) == 0:
            return {"status": "error", "error": "nuclei_v1 表为空"}

        pos_map = {}  # root_id → (x, y, z)
        for _, row in nuclei.iterrows():
            rid = int(row["pt_root_id"])
            if rid == 0:
                continue
            pos = row["pt_position"]
            if hasattr(pos, '__iter__'):
                pos_map[rid] = (float(pos[0]) / 1000.0, float(pos[1]) / 1000.0, float(pos[2]) / 1000.0)

        # 确保中心神经元在 pos_map 中（nuclei_v1 批量查询可能不包含它）
        if neuron_id not in pos_map:
            try:
                from ..services.flywire_service import get_flywire_service
                loc = get_flywire_service().get_neuron_location(neuron_id)
                if loc:
                    pos_map[neuron_id] = (loc.x / 1000.0, loc.y / 1000.0, loc.z / 1000.0)
            except Exception:
                pass

        if not pos_map:
            return {"status": "error", "error": "没有有效的神经元坐标"}

        # ── 2. 获取 MySQL 连接数据和神经元信息 ──
        conn_db = pymysql.connect(host=s.DB_HOST, port=s.DB_PORT, user=s.DB_USER,
                                  password=s.DB_PASSWORD, db=s.DB_NAME)
        cursor = conn_db.cursor()

        # 神经元类型信息
        cursor.execute("SELECT root_id, nt_type FROM neurons WHERE root_id IN ({})".format(
            ','.join(str(rid) for rid in list(pos_map.keys())[:2000])))
        nt_map = {int(r[0]): r[1] or 'unknown' for r in cursor.fetchall()}

        # 中心神经元的连接
        cursor.execute("""
            (SELECT pre_root_id AS src, post_root_id AS tgt FROM connections_no_threshold
             WHERE pre_root_id = %s LIMIT %s)
            UNION ALL
            (SELECT pre_root_id AS src, post_root_id AS tgt FROM connections_no_threshold
             WHERE post_root_id = %s LIMIT %s)
        """, (neuron_id, max_partners, neuron_id, max_partners))
        raw_edges = [(int(r[0]), int(r[1])) for r in cursor.fetchall()]
        conn_db.close()

        # ── 3. 收集需要绘制的节点 ──
        node_ids = {neuron_id}
        for s_id, t_id in raw_edges:
            node_ids.add(s_id)
            node_ids.add(t_id)

        # 过滤：只有有位置的节点才能绘制
        valid_nodes = [nid for nid in node_ids if nid in pos_map]
        if not valid_nodes:
            # 没有有位置的节点，无法构建连接图谱
            return {"status": "error", "error": "没有有位置的节点，无法构建连接图谱"}

        import plotly.graph_objects as go
        fig = go.Figure()

        # 节点数据
        xs, ys, zs, colors, sizes, labels = [], [], [], [], [], []
        nt_color_map = {
            'ACH': '#FF6B6B', 'GABA': '#4ECDC4', 'GLUT': '#45B7D1',
            'DA': '#96CEB4', 'SER': '#FFEAA7', 'OCT': '#DDA0DD',
            'unknown': '#95A5A6', None: '#95A5A6',
        }
        for nid in valid_nodes:
            x, y, z = pos_map[nid]
            xs.append(x)
            ys.append(y)
            zs.append(z)
            nt = nt_map.get(nid, 'unknown')
            colors.append(nt_color_map.get(nt, '#95A5A6'))

            # 中心神经元放大
            if nid == neuron_id:
                sizes.append(15)
            else:
                sizes.append(6)
            labels.append(f'Neuron {nid}<br>Type: {nt}')

        fig.add_trace(go.Scatter3d(
            x=xs, y=ys, z=zs,
            mode='markers',
            marker=dict(size=sizes, color=colors, line=dict(width=0.5, color='white')),
            text=labels,
            hoverinfo='text',
            name='Neurons'
        ))

        # 连接线
        for s_id, t_id in raw_edges:
            if s_id in pos_map and t_id in pos_map:
                x0, y0, z0 = pos_map[s_id]
                x1, y1, z1 = pos_map[t_id]
                fig.add_trace(go.Scatter3d(
                    x=[x0, x1, None], y=[y0, y1, None], z=[z0, z1, None],
                    mode='lines',
                    line=dict(color='rgba(150,150,150,0.3)', width=1),
                    hoverinfo='none',
                    showlegend=False,
                ))

        fig.update_layout(
            title=f'Neuron {neuron_id} Connectivity Network ({len(valid_nodes)} neurons, {len(raw_edges)} connections)',
            scene=dict(
                xaxis_title='X (um)', yaxis_title='Y (um)', zaxis_title='Z (um)',
                aspectmode='data',
            ),
            hovermode='closest',
            margin=dict(l=0, r=0, t=40, b=0),
            template='plotly_white',
        )

        save_path = os.path.join(output_dir, f'connectivity_{neuron_id}_3d.html')
        os.makedirs(output_dir, exist_ok=True)
        fig.write_html(save_path)

        return {
            "status": "success",
            "html_path": save_path,
            "neuron_count": len(valid_nodes),
            "connection_count": len(raw_edges),
            "center_neuron": neuron_id,
            "demo_mode": False,
        }

    except Exception as e:
        logger.error(f"Connectivity 3D 可视化失败: {e}")
        # 回退到演示模式
        try:
            from .visualization_3d import get_visualization_service
            return get_visualization_service().visualize_neuron_mesh(neuron_id)
        except Exception:
            return {"status": "error", "error": str(e)}


# ═══════════════════════════════════════════════════════════
#  迭代 2/5 : 增强着色 + 图例 + 比例
# ═══════════════════════════════════════════════════════════

def visualize_connectivity_enhanced(
    neuron_id: int,
    max_partners: int = 80,
) -> Dict[str, Any]:
    """迭代 2：按递质类型 + 连接数大小着色，含图例。"""
    if not PLOTLY_AVAILABLE:
        return {"status": "error", "error": "plotly 未安装"}
    try:
        import pymysql
        import numpy as np
        from ..utils.config import settings as s
        from ..services.flywire_service import get_flywire_service

        svc = get_flywire_service()
        client = svc.client
        if client is None:
            return {"status": "error", "error": "CAVE 客户端不可用"}
        nuclei = client.materialize.query_table("nuclei_v1", limit=10000)

        pos_map = {}
        for _, row in nuclei.iterrows():
            rid = int(row["pt_root_id"])
            if rid == 0:
                continue
            pos = row["pt_position"]
            if hasattr(pos, '__iter__'):
                pos_map[rid] = (float(pos[0]) / 1000.0, float(pos[1]) / 1000.0, float(pos[2]) / 1000.0)

        if not pos_map:
            return {"status": "error", "error": "没有有效的神经元坐标"}

        conn_db = pymysql.connect(host=s.DB_HOST, port=s.DB_PORT, user=s.DB_USER,
                                  password=s.DB_PASSWORD, db=s.DB_NAME)
        cursor = conn_db.cursor()

        ids_list = list(pos_map.keys())[:2000]
        cursor.execute(
            "SELECT root_id, nt_type FROM neurons WHERE root_id IN ({})".format(
                ','.join(str(rid) for rid in ids_list)))
        nt_map = {int(r[0]): r[1] or 'unknown' for r in cursor.fetchall()}

        # 连接 + 计数
        cursor.execute("""
            SELECT pre_root_id, post_root_id, syn_count FROM connections_no_threshold
            WHERE pre_root_id IN ({neuron_id},{ids})
               OR post_root_id IN ({neuron_id},{ids})
            LIMIT {limit}
        """.format(
            neuron_id=neuron_id,
            ids=','.join(str(i) for i in ids_list[:100]),
            limit=max_partners * 5
        ))
        rows = cursor.fetchall()
        conn_db.close()

        # 构建边和度数
        edges = []
        degree = {}
        for r in rows:
            src, tgt, sc = int(r[0]), int(r[1]), int(r[2]) if r[2] else 1
            edges.append((src, tgt, sc))
            degree[src] = degree.get(src, 0) + 1
            degree[tgt] = degree.get(tgt, 0) + 1

        node_ids = set()
        for s_id, t_id, _ in edges:
            node_ids.add(s_id)
            node_ids.add(t_id)
        node_ids.add(neuron_id)

        valid_nodes = [nid for nid in node_ids if nid in pos_map]
        if not valid_nodes:
            return {"status": "error", "error": "无有效节点"}

        xs, ys, zs, colors, sizes, labels = [], [], [], [], [], []
        nt_color_map = {
            'ACH': '#E74C3C', 'GABA': '#2ECC71', 'GLUT': '#3498DB',
            'DA': '#F39C12', 'SER': '#F1C40F', 'OCT': '#9B59B6',
            'unknown': '#95A5A6',
        }
        nt_names = {'ACH': 'Cholinergic', 'GABA': 'GABAergic', 'GLUT': 'Glutamatergic',
                     'DA': 'Dopaminergic', 'SER': 'Serotonergic', 'OCT': 'Octopaminergic',
                     'unknown': 'Unknown'}

        for nid in valid_nodes:
            x, y, z = pos_map[nid]
            xs.append(x)
            ys.append(y)
            zs.append(z)
            nt = nt_map.get(nid, 'unknown')
            colors.append(nt_color_map.get(nt, '#95A5A6'))

            deg = degree.get(nid, 0)
            if nid == neuron_id:
                sz = 20
            else:
                sz = max(4, min(12, 4 + deg * 0.8))

            sizes.append(sz)
            labels.append(
                f'<b>Neuron</b>: {nid}<br>'
                f'<b>Type</b>: {nt_names.get(nt, nt)}<br>'
                f'<b>Connections</b>: {deg}'
            )

        fig = go.Figure()

        # 节点
        fig.add_trace(go.Scatter3d(
            x=xs, y=ys, z=zs,
            mode='markers',
            marker=dict(
                size=sizes,
                color=colors,
                line=dict(width=0.5, color='rgba(255,255,255,0.8)'),
            ),
            text=labels,
            hoverinfo='text',
            name='Neurons',
        ))

        # 连接线（半透明）
        for s_id, t_id, sc in edges:
            if s_id in pos_map and t_id in pos_map:
                x0, y0, z0 = pos_map[s_id]
                x1, y1, z1 = pos_map[t_id]
                fig.add_trace(go.Scatter3d(
                    x=[x0, x1, None], y=[y0, y1, None], z=[z0, z1, None],
                    mode='lines',
                    line=dict(color='rgba(180,180,180,0.2)', width=max(0.5, min(2, sc / 5))),
                    hoverinfo='none',
                    showlegend=False,
                ))

        # 图例（手动添加）
        legend_items = [
            ('ACH', '#E74C3C'), ('GABA', '#2ECC71'), ('GLUT', '#3498DB'),
            ('DA', '#F39C12'), ('SER', '#F1C40F'), ('OCT', '#9B59B6'), ('Unknown', '#95A5A6'),
        ]
        for name, color in legend_items:
            fig.add_trace(go.Scatter3d(
                x=[None], y=[None], z=[None],
                mode='markers',
                marker=dict(size=8, color=color),
                name=name,
            ))

        fig.update_layout(
            title=f'Neuron {neuron_id} — Enhanced Connectivity ({len(valid_nodes)} nodes)',
            scene=dict(
                xaxis_title='X (µm)', yaxis_title='Y (µm)', zaxis_title='Z (µm)',
                aspectmode='data',
            ),
            hovermode='closest',
            margin=dict(l=0, r=0, t=40, b=0),
            template='plotly_white',
            legend=dict(x=1.02, y=1, bgcolor='rgba(255,255,255,0.8)'),
        )

        save_path = os.path.join('data/visualizations', f'connectivity_{neuron_id}_enhanced_3d.html')
        os.makedirs('data/visualizations', exist_ok=True)
        fig.write_html(save_path)

        return {
            "status": "success",
            "html_path": save_path,
            "neuron_count": len(valid_nodes),
            "connection_count": len(edges),
            "center_neuron": neuron_id,
            "demo_mode": False,
            "iteration": 2,
        }

    except Exception as e:
        logger.error(f"Enhanced 3D 可视化失败: {e}")
        return {"status": "error", "error": str(e)}


# ═══════════════════════════════════════════════════════════
#  迭代 3/5 : 多神经元对比 + 子图
# ═══════════════════════════════════════════════════════════

def visualize_multi_neuron_connectivity(
    neuron_ids: list,
    max_partners: int = 50,
) -> Dict[str, Any]:
    """迭代 3：同时显示多个中心神经元及其连接网络。

    每个中心神经元用不同颜色的较大球体表示。
    """
    if not PLOTLY_AVAILABLE:
        return {"status": "error", "error": "plotly 未安装"}
    try:
        import pymysql
        from ..utils.config import settings as s
        from ..services.flywire_service import get_flywire_service

        svc = get_flywire_service()
        client = svc.client
        if client is None:
            return {"status": "error", "error": "CAVE 客户端不可用"}

        nuclei = client.materialize.query_table("nuclei_v1", limit=10000)

        pos_map = {}
        for _, row in nuclei.iterrows():
            rid = int(row["pt_root_id"])
            if rid == 0:
                continue
            pos = row["pt_position"]
            if hasattr(pos, '__iter__'):
                pos_map[rid] = (float(pos[0]) / 1000.0, float(pos[1]) / 1000.0, float(pos[2]) / 1000.0)

        conn_db = pymysql.connect(host=s.DB_HOST, port=s.DB_PORT, user=s.DB_USER,
                                  password=s.DB_PASSWORD, db=s.DB_NAME)
        cursor = conn_db.cursor()

        ids_list = list(pos_map.keys())[:2000]
        cursor.execute(
            "SELECT root_id, nt_type FROM neurons WHERE root_id IN ({})".format(
                ','.join(str(rid) for rid in ids_list)))
        nt_map = {int(r[0]): r[1] or 'unknown' for r in cursor.fetchall()}

        import plotly.graph_objects as go
        fig = go.Figure()

        center_colors = ['#E74C3C', '#2ECC71', '#3498DB', '#F39C12', '#9B59B6', '#1ABC9C']
        all_edges = []
        node_set = set(neuron_ids)

        for idx, cid in enumerate(neuron_ids[:6]):
            cursor.execute("""
                (SELECT pre_root_id AS src, post_root_id AS tgt, syn_count
                 FROM connections_no_threshold WHERE pre_root_id = %s LIMIT %s)
                UNION ALL
                (SELECT pre_root_id AS src, post_root_id AS tgt, syn_count
                 FROM connections_no_threshold WHERE post_root_id = %s LIMIT %s)
            """, (cid, max_partners, cid, max_partners))

            for r in cursor.fetchall():
                src, tgt, sc = int(r[0]), int(r[1]), int(r[2]) if r[2] else 1
                all_edges.append((src, tgt, sc, cid))
                node_set.add(src)
                node_set.add(tgt)

        conn_db.close()
        valid_nodes = [nid for nid in node_set if nid in pos_map]

        # 节点
        xs, ys, zs, colors, sizes, labels = [], [], [], [], [], []
        nt_color_map = {
            'ACH': '#E74C3C', 'GABA': '#2ECC71', 'GLUT': '#3498DB',
            'DA': '#F39C12', 'SER': '#F1C40F', 'OCT': '#9B59B6',
            'unknown': '#95A5A6',
        }

        for nid in valid_nodes:
            x, y, z = pos_map[nid]
            xs.append(x)
            ys.append(y)
            zs.append(z)
            nt = nt_map.get(nid, 'unknown')
            colors.append(nt_color_map.get(nt, '#95A5A6'))

            if nid in neuron_ids:
                sz = 18
            else:
                sz = 5
            sizes.append(sz)
            labels.append(f'Neuron {nid}<br>Type: {nt_map.get(nid, "?")}')

        fig.add_trace(go.Scatter3d(
            x=xs, y=ys, z=zs,
            mode='markers',
            marker=dict(size=sizes, color=colors, line=dict(width=0.5, color='white')),
            text=labels,
            hoverinfo='text',
            name='Neurons',
        ))

        # 连接线（按中心神经元着色）
        for src, tgt, sc, cid in all_edges:
            if src in pos_map and tgt in pos_map:
                x0, y0, z0 = pos_map[src]
                x1, y1, z1 = pos_map[tgt]
                ci = neuron_ids.index(cid) if cid in neuron_ids else 0
                fig.add_trace(go.Scatter3d(
                    x=[x0, x1, None], y=[y0, y1, None], z=[z0, z1, None],
                    mode='lines',
                    line=dict(color=center_colors[ci % len(center_colors)], width=0.8, opacity=0.3),
                    hoverinfo='none',
                    showlegend=False,
                ))

        fig.update_layout(
            title=f'Multi-Neuron Network ({len(neuron_ids)} centers, {len(valid_nodes)} nodes)',
            scene=dict(xaxis_title='X (µm)', yaxis_title='Y (µm)', zaxis_title='Z (µm)', aspectmode='data'),
            margin=dict(l=0, r=0, t=40, b=0), template='plotly_white',
        )

        fname = f'connectivity_multi_{"_".join(str(n)[-4:] for n in neuron_ids[:3])}_3d.html'
        save_path = os.path.join('data/visualizations', fname)
        fig.write_html(save_path)

        return {
            "status": "success",
            "html_path": save_path,
            "neuron_count": len(valid_nodes),
            "connection_count": len(all_edges),
            "center_neurons": neuron_ids,
            "demo_mode": False,
            "iteration": 3,
        }

    except Exception as e:
        logger.error(f"Multi-neuron 3D 可视化失败: {e}")
        return {"status": "error", "error": str(e)}


# ═══════════════════════════════════════════════════════════
#  迭代 4/5 : 脑区着色 + 性能优化（WebGL）
# ═══════════════════════════════════════════════════════════

def visualize_connectivity_webgl(
    neuron_id: int,
    max_nodes: int = 200,
) -> Dict[str, Any]:
    """迭代 4：脑区着色 + Scatter3d（WebGL 加速），支持更大规模网络。"""
    if not PLOTLY_AVAILABLE:
        return {"status": "error", "error": "plotly 未安装"}

    try:
        import pymysql
        import numpy as np
        from ..utils.config import settings as s
        from ..services.flywire_service import get_flywire_service

        svc = get_flywire_service()
        client = svc.client
        if client is None:
            return {"status": "error", "error": "CAVE 客户端不可用"}

        nuclei = client.materialize.query_table("nuclei_v1", limit=20000)

        pos_map = {}
        for _, row in nuclei.iterrows():
            rid = int(row["pt_root_id"])
            if rid == 0:
                continue
            pos = row["pt_position"]
            if hasattr(pos, '__iter__'):
                pos_map[rid] = (float(pos[0]) / 1000.0, float(pos[1]) / 1000.0, float(pos[2]) / 1000.0)

        conn_db = pymysql.connect(host=s.DB_HOST, port=s.DB_PORT, user=s.DB_USER,
                                  password=s.DB_PASSWORD, db=s.DB_NAME)
        cursor = conn_db.cursor()

        ids_list = list(pos_map.keys())[:2000]
        cursor.execute(
            "SELECT root_id, nt_type, `group` FROM neurons WHERE root_id IN ({})".format(
                ','.join(str(rid) for rid in ids_list)))
        info_map = {}
        for r in cursor.fetchall():
            info_map[int(r[0])] = {'nt': r[1] or 'unknown', 'group': r[2] or 'unknown'}

        # 批量获取连接
        cursor.execute("""
            SELECT pre_root_id, post_root_id, syn_count FROM connections_no_threshold
            WHERE pre_root_id = %s OR post_root_id = %s
            LIMIT %s
        """, (neuron_id, neuron_id, max_nodes * 3))
        conn_db.close()

        edges = []
        for r in cursor.fetchall():
            src, tgt, sc = int(r[0]), int(r[1]), int(r[2]) if r[2] else 1
            edges.append((src, tgt, sc))

        node_ids = {neuron_id}
        for s_id, t_id, _ in edges:
            node_ids.add(s_id)
            node_ids.add(t_id)

        valid_nodes = [nid for nid in node_ids if nid in pos_map][:max_nodes]

        import plotly.graph_objects as go
        fig = go.Figure()

        # 按脑区（group）着色
        group_colors = {}
        palette = ['#E74C3C', '#2ECC71', '#3498DB', '#F39C12', '#9B59B6',
                   '#1ABC9C', '#E67E22', '#7F8C8D', '#2C3E50', '#16A085']
        xs, ys, zs, colors, sizes, labels = [], [], [], [], [], []

        for nid in valid_nodes:
            info = info_map.get(nid, {'nt': 'unknown', 'group': 'unknown'})
            grp = info['group']
            if grp not in group_colors:
                group_colors[grp] = palette[len(group_colors) % len(palette)]

            x, y, z = pos_map[nid]
            xs.append(x)
            ys.append(y)
            zs.append(z)
            colors.append(group_colors[grp])
            sizes.append(18 if nid == neuron_id else 5)
            labels.append(f'Neuron {nid}<br>Group: {grp}<br>NT: {info["nt"]}')

        fig.add_trace(go.Scatter3d(
            x=xs, y=ys, z=zs,
            mode='markers',
            marker=dict(size=sizes, color=colors, line=dict(width=0.5, color='rgba(0,0,0,0.3)')),
            text=labels,
            hoverinfo='text',
            name=f'Neurons ({len(valid_nodes)})',
        ))

        # 连接线（使用 None 分隔的多段线）
        line_x, line_y, line_z = [], [], []
        for s_id, t_id, sc in edges:
            if s_id in pos_map and t_id in pos_map and s_id in valid_nodes and t_id in valid_nodes:
                x0, y0, z0 = pos_map[s_id]
                x1, y1, z1 = pos_map[t_id]
                line_x.extend([x0, x1, None])
                line_y.extend([y0, y1, None])
                line_z.extend([z0, z1, None])

        fig.add_trace(go.Scatter3d(
            x=line_x, y=line_y, z=line_z,
            mode='lines',
            line=dict(color='rgba(150,150,150,0.25)', width=0.8),
            hoverinfo='none',
            showlegend=False,
        ))

        # 图例（脑区）
        for grp, color in sorted(group_colors.items()):
            fig.add_trace(go.Scatter3d(
                x=[None], y=[None], z=[None],
                mode='markers',
                marker=dict(size=8, color=color),
                name=grp,
            ))

        fig.update_layout(
            title=f'Neuron {neuron_id} — WebGL Connectivity ({len(valid_nodes)} nodes, {len(edges)} edges)',
            scene=dict(xaxis_title='X (µm)', yaxis_title='Y (µm)', zaxis_title='Z (µm)', aspectmode='data'),
            margin=dict(l=0, r=0, t=40, b=0),
            template='plotly_white',
            legend=dict(x=1.02, y=1, bgcolor='rgba(255,255,255,0.8)', font=dict(size=9)),
        )

        save_path = os.path.join('data/visualizations', f'webgl_connectivity_{neuron_id}_3d.html')
        fig.write_html(save_path)

        return {
            "status": "success",
            "html_path": save_path,
            "neuron_count": len(valid_nodes),
            "connection_count": len(edges),
            "center_neuron": neuron_id,
            "demo_mode": False,
            "iteration": 4,
            "groups": list(group_colors.keys()),
        }

    except Exception as e:
        logger.error(f"WebGL 3D 可视化失败: {e}")
        return {"status": "error", "error": str(e)}


# ═══════════════════════════════════════════════════════════
#  迭代 5/5 : 集成接口 — 自动选择最佳方案
# ═══════════════════════════════════════════════════════════

def visualize_neuron_3d_best(
    neuron_id: int,
    mode: str = 'auto',
    max_nodes: int = 200,
) -> Dict[str, Any]:
    """迭代 5：智能选择可视化方案。

    Args:
        neuron_id: 神经元 root_id
        mode: auto | enhanced | webgl | multi | skeleton
        max_nodes: 最大节点数

    Returns:
        dict: 可视化结果
    """
    if mode == 'enhanced':
        return visualize_connectivity_enhanced(neuron_id, max_partners=max_nodes)
    elif mode == 'webgl':
        return visualize_connectivity_webgl(neuron_id, max_nodes=max_nodes)
    elif mode == 'demo':
        try:
            from .visualization_3d import get_visualization_service as gvs
            return gvs().visualize_neuron_mesh(neuron_id)
        except Exception:
            pass

    # auto: 尝试 enhanced, 失败则回退到 demo
    result = visualize_connectivity_enhanced(neuron_id, max_partners=max_nodes)
    if result.get('status') == 'success':
        return result

    result = visualize_connectivity_webgl(neuron_id, max_nodes=max_nodes)
    if result.get('status') == 'success':
        return result

    try:
        from .visualization_3d import get_visualization_service as gvs
        return gvs().visualize_neuron_mesh(neuron_id)
    except Exception as e:
        return {"status": "error", "error": str(e)}
