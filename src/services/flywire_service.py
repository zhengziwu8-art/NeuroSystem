"""
[🟡 扩展] FlyWire 数据服务 — CAVEclient 封装
重要性: ⭐⭐ (数据层核心，但当前执行路径未调用)
调用方: FlyWireAgent (lazy)
功能: 封装 CAVEclient，提供神经元上下游连接查询、位置查询、Neuroglancer URL 生成
"""
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import numpy as np

try:
    from caveclient import CAVEclient
    CAVE_AVAILABLE = True
except ImportError:
    CAVE_AVAILABLE = False
    CAVEclient = None

from ..utils.config import settings
from ..utils.logger import logger


@dataclass
class SynapseConnection:
    """突触连接数据类"""
    partner_id: int
    synapse_count: int
    nt_type: Optional[str] = None
    avg_score: float = 0.0


@dataclass
class NeuronLocation:
    """神经元位置数据类"""
    root_id: int
    x: float
    y: float
    z: float
    supervoxel_id: Optional[int] = None


class FlyWireService:
    """FlyWire 数据查询服务"""
    
    def __init__(self, datastack: str = None):
        self.datastack = datastack or settings.CAVE_DATASTACK
        self._client = None
        self._initialized = False
        
    @property
    def client(self) -> Optional[Any]:
        """延迟初始化 CAVEclient"""
        if not self._initialized:
            self._initialize_client()
        return self._client
    
    def _initialize_client(self):
        """初始化 CAVEclient 连接"""
        self._initialized = True
        
        if not CAVE_AVAILABLE:
            logger.warning("CAVEclient 未安装，将使用模拟数据")
            return
            
        try:
            self._client = CAVEclient(self.datastack)
            logger.info(f"成功连接到 CAVE 数据栈: {self.datastack}")
        except Exception as e:
            logger.error(f"连接 CAVE 失败: {e}")
            self._client = None
    
    def get_downstream_partners(
        self, 
        root_id: int, 
        threshold: int = 5
    ) -> List[SynapseConnection]:
        """查询神经元的下游连接（突触后神经元）"""
        if self.client is None:
            logger.warning("CAVE 客户端不可用，返回模拟数据")
            return self._generate_mock_connections(root_id, "downstream")
        
        try:
            syn_table = self.client.materialize.query_table(
                "synapses_nt_v1",
                filter_in_dict={"pre_pt_root_id": [root_id]}
            )
            
            partner_counts = syn_table.groupby("post_pt_root_id").agg({
                "id": "count",
                "connection_score": "mean",
            }).reset_index()
            
            partner_counts.columns = ["partner_id", "synapse_count", "avg_score"]
            strong = partner_counts[partner_counts["synapse_count"] >= threshold]
            
            # 确定每条连接的显性递质
            nt_cols = ["gaba", "ach", "glut", "oct", "ser", "da"]
            partner_nt = syn_table.groupby("post_pt_root_id")[nt_cols].mean()
            
            connections = []
            for _, row in strong.iterrows():
                pid = int(row["partner_id"])
                if pid in partner_nt.index:
                    nt_scores = partner_nt.loc[pid]
                    max_nt = nt_scores.idxmax() if nt_scores.max() > 0 else None
                    nt_type = {
                        "gaba": "GABA",
                        "ach": "ACH",
                        "glut": "GLUT",
                        "oct": "OCT",
                        "ser": "SER",
                        "da": "DOP",
                    }.get(max_nt)
                else:
                    nt_type = None
                conn = SynapseConnection(
                    partner_id=pid,
                    synapse_count=int(row["synapse_count"]),
                    nt_type=nt_type,
                    avg_score=float(row["avg_score"]),
                )
                connections.append(conn)
            
            connections.sort(key=lambda x: x.synapse_count, reverse=True)
            logger.info(f"找到 {len(connections)} 个下游连接 (阈值={threshold})")
            return connections
            
        except Exception as e:
            logger.error(f"查询下游连接失败: {e}")
            return self._generate_mock_connections(root_id, "downstream")
    
    def get_upstream_partners(
        self, 
        root_id: int, 
        threshold: int = 5
    ) -> List[SynapseConnection]:
        """查询神经元的上游连接（突触前神经元）"""
        if self.client is None:
            logger.warning("CAVE 客户端不可用，返回模拟数据")
            return self._generate_mock_connections(root_id, "upstream")
        
        try:
            syn_table = self.client.materialize.query_table(
                "synapses_nt_v1",
                filter_in_dict={"post_pt_root_id": [root_id]}
            )
            
            partner_counts = syn_table.groupby("pre_pt_root_id").agg({
                "id": "count",
                "connection_score": "mean",
            }).reset_index()
            
            partner_counts.columns = ["partner_id", "synapse_count", "avg_score"]
            strong = partner_counts[partner_counts["synapse_count"] >= threshold]
            
            # 确定每条连接的显性递质
            nt_cols = ["gaba", "ach", "glut", "oct", "ser", "da"]
            partner_nt = syn_table.groupby("pre_pt_root_id")[nt_cols].mean()
            
            connections = []
            for _, row in strong.iterrows():
                pid = int(row["partner_id"])
                if pid in partner_nt.index:
                    nt_scores = partner_nt.loc[pid]
                    max_nt = nt_scores.idxmax() if nt_scores.max() > 0 else None
                    nt_type = {
                        "gaba": "GABA",
                        "ach": "ACH",
                        "glut": "GLUT",
                        "oct": "OCT",
                        "ser": "SER",
                        "da": "DOP",
                    }.get(max_nt)
                else:
                    nt_type = None
                conn = SynapseConnection(
                    partner_id=pid,
                    synapse_count=int(row["synapse_count"]),
                    nt_type=nt_type,
                    avg_score=float(row["avg_score"]),
                )
                connections.append(conn)
            
            connections.sort(key=lambda x: x.synapse_count, reverse=True)
            logger.info(f"找到 {len(connections)} 个上游连接 (阈值={threshold})")
            return connections
            
        except Exception as e:
            logger.error(f"查询上游连接失败: {e}")
            return self._generate_mock_connections(root_id, "upstream")
    
    def get_neuron_location(self, root_id: int) -> Optional[NeuronLocation]:
        """获取神经元的空间坐标"""
        if self.client is None:
            return self._generate_mock_location(root_id)
        
        try:
            neuron_info = self.client.materialize.query_table(
                "nuclei_v1",
                filter_in_dict={"pt_root_id": [root_id]}
            )
            
            if len(neuron_info) > 0:
                row = neuron_info.iloc[0]
                pt_position = row.get("pt_position", [0, 0, 0])
                
                return NeuronLocation(
                    root_id=root_id,
                    x=float(pt_position[0]),
                    y=float(pt_position[1]),
                    z=float(pt_position[2]),
                    supervoxel_id=row.get("pt_supervoxel_id")
                )
            else:
                return self._generate_mock_location(root_id)
                
        except Exception as e:
            logger.error(f"获取神经元位置失败: {e}")
            return self._generate_mock_location(root_id)
    
    def get_neuron_info(self, root_id: int) -> Dict[str, Any]:
        """获取神经元基本信息（位置 + 上下游计数）。
        
        Args:
            root_id: 神经元 root ID
            
        Returns:
            dict: {root_id, location, downstream_count, upstream_count}
        """
        location = self.get_neuron_location(root_id)
        try:
            downstream = self.get_downstream_partners(root_id)
            upstream = self.get_upstream_partners(root_id)
            return {
                "success": True,
                "root_id": root_id,
                "location": {
                    "x": location.x if location else None,
                    "y": location.y if location else None,
                    "z": location.z if location else None,
                } if location else None,
                "downstream_count": len(downstream),
                "upstream_count": len(upstream),
                "total_connections": len(downstream) + len(upstream),
            }
        except Exception as e:
            logger.warning(f"获取神经元 {root_id} 上下游信息失败: {e}")
            return {
                "success": True,
                "root_id": root_id,
                "location": {
                    "x": location.x if location else None,
                    "y": location.y if location else None,
                    "z": location.z if location else None,
                } if location else None,
                "downstream_count": 0,
                "upstream_count": 0,
                "note": "上下游计数不可用",
            }

    def get_neuroglancer_url(
        self, 
        root_ids: List[int],
        center_coord: Optional[Tuple[float, float, float]] = None
    ) -> str:
        """生成 Neuroglancer 可视化链接"""
        import urllib.parse
        
        base_url = "https://ngl.flywire.ai/#!"
        segments = ",".join(str(rid) for rid in root_ids[:50])
        
        if center_coord:
            position = f'"position":[{center_coord[0]},{center_coord[1]},{center_coord[2]}]'
        else:
            position = '"position":[119412,62016,3539]'
        
        state = (
            '{"layers":['
            '{"type":"segmentation",'
            '"source":"precomputed://gs://flywire_v141_m783",'
            f'"segments":[{segments}],'
            '"name":"segmentation"}],'
            f'{position},'
            '"projectionScale":3000}'
        )
        
        encoded_state = urllib.parse.quote(state, safe='')
        return f"{base_url}{encoded_state}"
    
    def query_neuropil_pathway(
        self, 
        source_neuropil: str, 
        target_neuropil: str = None,
        limit: int = 200000
    ) -> Dict[str, Any]:
        """通过 CAVE API 查询脑区间的突触通路。

        单脑区：返回该脑区突触的目标脑区分布。
        跨脑区：通过 pre_pt_root_id 自连接，找在 source 和 target 脑区都有突触的神经元通路。

        注意：flywire_fafb_public 数据栈的 fly_synapses_neuropil_v6 表数据量有限，
        如果返回 0 结果，请尝试 MySQL 模式使用本地 connections_no_threshold 表。

        Args:
            source_neuropil: 源脑区前缀（如 'AL', 'MB_CA'，支持 LIKE 模糊匹配）
            target_neuropil: 目标脑区前缀，可选
            limit: 查询行数上限
        """
        if self.client is None:
            return {"success": False, "error": "CAVE 客户端不可用"}

        try:
            tbl = self.client.materialize.query_table(
                "fly_synapses_neuropil_v6",
                limit=limit
            )
            
            # 源脑区过滤
            src_mask = tbl["neuropil"].str.startswith(source_neuropil, na=False)
            src_tbl = tbl[src_mask]
            src_neuron_ids = set(src_tbl["pre_pt_root_id"].unique())
            
            if target_neuropil:
                # 目标脑区：在源神经元中也查
                tgt_mask = tbl["neuropil"].str.startswith(target_neuropil, na=False)
                tgt_tbl = tbl[tgt_mask]
                
                # 找同时在两个脑区有突触的神经元
                common_ids = src_neuron_ids & set(tgt_tbl["pre_pt_root_id"].unique())
                
                # 统计这些神经元的通路数
                pathway_count = 0
                for nid in common_ids:
                    n_src = len(src_tbl[src_tbl["pre_pt_root_id"] == nid])
                    n_tgt = len(tgt_tbl[tgt_tbl["pre_pt_root_id"] == nid])
                    pathway_count += min(n_src, n_tgt)  # 保守估计
                
                result = {
                    "success": True,
                    "source": source_neuropil,
                    "target": target_neuropil,
                    "source_synapses": len(src_tbl),
                    "target_synapses": len(tgt_tbl),
                    "shared_neurons": len(common_ids),
                    "pathway_count": pathway_count,
                    "source_neuron_count": len(src_neuron_ids),
                }
            else:
                # 分布查询
                dist = src_tbl["neuropil"].value_counts().head(10).to_dict()
                result = {
                    "success": True,
                    "source": source_neuropil,
                    "synapse_count": len(src_tbl),
                    "neuron_count": len(src_neuron_ids),
                    "distribution": dist,
                }
            
            logger.info(
                f"Neuropil 通路: {source_neuropil} -> {target_neuropil or 'ALL'}: "
                f"{result.get('shared_neurons', 0)} 共享神经元"
            )
            return result

        except Exception as e:
            logger.error(f"Neuropil 通路查询失败: {e}")
            return {"success": False, "error": str(e)}

    def query_annotation_stats(
        self,
        classification_system: str = None,
    ) -> Dict[str, Any]:
        """通过 CAVE hierarchical_neuron_annotations 查询神经元分类统计。

        Args:
            classification_system: 分类体系名称，如 'super_class', 'cell_type'。
                                  为 None 则返回所有体系的统计。

        Returns:
            dict: {classifications, total_neurons, by_system}
        """
        if self.client is None:
            return {"success": False, "error": "CAVE 客户端不可用"}

        try:
            tbl = self.client.materialize.query_table(
                "hierarchical_neuron_annotations",
                limit=20000
            )

            result = {
                "success": True,
                "total_annotations": len(tbl),
                "unique_neurons": tbl["pt_root_id"].nunique(),
            }

            if classification_system:
                sub = tbl[tbl["classification_system"] == classification_system]
                result["system"] = classification_system
                result["categories"] = sub["cell_type"].value_counts().head(15).to_dict()
                result["category_count"] = len(result["categories"])
            else:
                result["by_system"] = {}
                for sys_name in tbl["classification_system"].unique():
                    sub = tbl[tbl["classification_system"] == sys_name]
                    result["by_system"][str(sys_name)] = {
                        "count": len(sub),
                        "top_categories": sub["cell_type"].value_counts().head(5).to_dict(),
                    }

            logger.info(f"Annotation stats: {result['total_annotations']} annotations, {result['unique_neurons']} neurons")
            return result

        except Exception as e:
            logger.error(f"Annotation stats query failed: {e}")
            return {"success": False, "error": str(e)}

    def query_neuropil_nt_distribution(
        self,
        neuropil_prefix: str,
        nt_type: str = None,
    ) -> Dict[str, Any]:
        """通过 CAVE fly_synapses_neuropil_v6 查询脑区递质分布。

        该表包含 gaba/ach/glut/oct/ser/da 等递质分数列，
        可统计各脑区中不同递质的突触占比。

        Args:
            neuropil_prefix: 脑区前缀（如 'AL', 'MB'）
            nt_type: 递质类型，可选（如 'gaba', 'ach'）。为 None 返回分布。

        Returns:
            dict: {synapse_count, neuron_count, nt_distribution}
        """
        if self.client is None:
            return {"success": False, "error": "CAVE 客户端不可用"}

        try:
            tbl = self.client.materialize.query_table(
                "fly_synapses_neuropil_v6",
                limit=10000
            )

            mask = tbl["neuropil"].str.startswith(neuropil_prefix, na=False)
            sub = tbl[mask]

            nt_cols = ["gaba", "ach", "glut", "oct", "ser", "da"]

            result = {
                "success": True,
                "neuropil_prefix": neuropil_prefix,
                "synapse_count": len(sub),
                "neuron_count": sub["pre_pt_root_id"].nunique(),
            }

            # 每行找出最大分数对应的递质作为主导递质
            nt_map = {"gaba": "GABA", "ach": "ACH", "glut": "GLUT",
                       "oct": "OCT", "ser": "SER", "da": "DOP"}
            dominant_nt = sub[nt_cols].idxmax(axis=1)
            nt_counts = dominant_nt.value_counts().to_dict()
            total = len(sub)
            result["nt_distribution"] = {
                nt_map.get(k, k.upper()): {
                    "count": int(v), 
                    "pct": round(100 * v / total, 1)
                }
                for k, v in sorted(nt_counts.items(), key=lambda x: -x[1])
            }

            if nt_type and nt_type.lower() in nt_cols:
                col = nt_type.lower()
                result["nt_type"] = nt_type.upper()
                result["mean_score"] = float(sub[col].mean())
                result["synapses_with_nt"] = result["nt_distribution"].get(nt_type.upper(), {}).get("count", 0)

            logger.info(f"NT distribution: {neuropil_prefix} -> {len(sub)} synapses")
            return result

        except Exception as e:
            logger.error(f"NT distribution query failed: {e}")
            return {"success": False, "error": str(e)}

    def get_circuit_data(
        self, 
        root_id: int, 
        threshold: int = 5,
        direction: str = "both"
    ) -> Dict[str, Any]:
        """获取完整的环路数据"""
        result = {
            "center_neuron": root_id,
            "center_location": None,
            "upstream": [],
            "downstream": [],
            "neuron_count": 1,
            "connection_count": 0,
            "neuroglancer_url": ""
        }
        
        center_loc = self.get_neuron_location(root_id)
        if center_loc:
            result["center_location"] = {
                "x": center_loc.x,
                "y": center_loc.y,
                "z": center_loc.z
            }
        
        all_ids = [root_id]
        
        if direction in ["upstream", "both"]:
            upstream = self.get_upstream_partners(root_id, threshold)
            result["upstream"] = [
                {"partner_id": c.partner_id, "synapse_count": c.synapse_count, "nt_type": c.nt_type}
                for c in upstream
            ]
            all_ids.extend([c.partner_id for c in upstream[:10]])
            result["connection_count"] += len(upstream)
        
        if direction in ["downstream", "both"]:
            downstream = self.get_downstream_partners(root_id, threshold)
            result["downstream"] = [
                {"partner_id": c.partner_id, "synapse_count": c.synapse_count, "nt_type": c.nt_type}
                for c in downstream
            ]
            all_ids.extend([c.partner_id for c in downstream[:10]])
            result["connection_count"] += len(downstream)
        
        result["neuron_count"] = len(set(all_ids))
        
        center_coord = None
        if center_loc:
            center_coord = (center_loc.x, center_loc.y, center_loc.z)
        result["neuroglancer_url"] = self.get_neuroglancer_url(all_ids, center_coord)
        
        return result
    
    def _generate_mock_connections(
        self, 
        root_id: int, 
        direction: str
    ) -> List[SynapseConnection]:
        """生成模拟连接数据"""
        np.random.seed(root_id % 10000)
        num_connections = np.random.randint(5, 15)
        
        connections = []
        for i in range(num_connections):
            conn = SynapseConnection(
                partner_id=np.random.randint(720575940000000000, 720575949999999999, dtype=np.int64),
                synapse_count=np.random.randint(5, 100),
                nt_type=np.random.choice(["ACH", "GABA", "GLUT", None]),
                avg_score=np.random.uniform(0.5, 1.0)
            )
            connections.append(conn)
        
        connections.sort(key=lambda x: x.synapse_count, reverse=True)
        return connections
    
    def _generate_mock_location(self, root_id: int) -> NeuronLocation:
        """生成模拟位置数据"""
        np.random.seed(root_id % 10000)
        return NeuronLocation(
            root_id=root_id,
            x=np.random.uniform(50000, 150000),
            y=np.random.uniform(30000, 90000),
            z=np.random.uniform(1000, 5000)
        )


# 全局服务实例
_flywire_service: Optional[FlyWireService] = None


def get_flywire_service() -> FlyWireService:
    """获取 FlyWire 服务实例"""
    global _flywire_service
    if _flywire_service is None:
        _flywire_service = FlyWireService()
    return _flywire_service
