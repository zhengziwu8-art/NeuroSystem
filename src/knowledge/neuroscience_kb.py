"""
[⚪ 遗留] CAVEclient 包装器（与 flywire_service.py 功能重叠）
重要性: ⭐ (遗留代码，未被任何活跃模块调用)
调用方: 无
说明: 另一个 CAVEclient 封装（class NeuroDataProvider），与 src/services/flywire_service.py 功能重叠
"""
import json
import os
from typing import Dict, List, Optional, Any
from pathlib import Path
import numpy as np
from caveclient import CAVEclient
from ..utils.logger import logger
from ..schemas.models import NeuronData


class NeuroDataProvider:
    """神经数据提供者 - 封装CAVEclient"""
    
    def __init__(self, datastack: str = "minnie65_public", token_path: str = None):
        """初始化数据提供者"""
        self.datastack = datastack
        self.token_path = token_path or os.path.expanduser("~/.cloudvolume/secrets/cave-secret.json")
        self.client = None
        self._connect()
    
    def _connect(self):
        """连接到CAVE服务"""
        try:
            self.client = CAVEclient(self.datastack)
            info = self.client.info.get_datastack_info()
            logger.info(f"成功连接到 {self.datastack}")
            logger.info(f"数据集信息: {info}")
        except Exception as e:
            logger.error(f"连接到 {self.datastack} 失败: {e}")
            raise
    
    def get_neuron(self, neuron_id: int) -> Optional[NeuronData]:
        """获取单个神经元信息"""
        try:
            # 获取神经元几何信息
            mesh = self.client.mesh(neuron_id)
            vertices = mesh.vertices
            
            # 获取突触信息
            synapses = self._get_synapses(neuron_id)
            
            neuron_data = NeuronData(
                neuron_id=neuron_id,
                location={
                    "center_x": float(np.mean(vertices[:, 0])),
                    "center_y": float(np.mean(vertices[:, 1])),
                    "center_z": float(np.mean(vertices[:, 2]))
                },
                synapses=synapses
            )
            
            logger.info(f"获取神经元 {neuron_id} 信息成功")
            return neuron_data
        
        except Exception as e:
            logger.error(f"获取神经元 {neuron_id} 信息失败: {e}")
            return None
    
    def get_synapses(self, neuron_id: int, direction: str = "post") -> List[Dict[str, Any]]:
        """获取突触信息
        
        Args:
            neuron_id: 神经元ID
            direction: 'pre' (输入) or 'post' (输出)
        """
        try:
            synapse_table = self.client.annotation.get_annotations(
                "synapses", 
                filter_equal_dict={"pre_pt_supervoxel_id" if direction == "pre" else "post_pt_supervoxel_id": neuron_id}
            )
            
            synapses = []
            for syn in synapse_table:
                synapses.append({
                    "id": syn.get("id"),
                    "pre_neuron": syn.get("pre_pt_supervoxel_id"),
                    "post_neuron": syn.get("post_pt_supervoxel_id"),
                    "size": syn.get("size", 0),
                    "location": syn.get("location", {})
                })
            
            return synapses
        
        except Exception as e:
            logger.warning(f"获取神经元 {neuron_id} 突触信息失败: {e}")
            return []
    
    def _get_synapses(self, neuron_id: int) -> List[Dict[str, Any]]:
        """获取突触信息（内部方法）"""
        synapses = []
        try:
            # 尝试获取输入突触
            pre_synapses = self.get_synapses(neuron_id, direction="pre")
            post_synapses = self.get_synapses(neuron_id, direction="post")
            synapses = pre_synapses + post_synapses
        except Exception as e:
            logger.warning(f"无法获取突触详细信息: {e}")
        
        return synapses
    
    def query_neurons_by_region(self, region: str, limit: int = 10) -> List[int]:
        """按脑区查询神经元"""
        try:
            # 这是一个示例实现，实际需要根据CAVE API的具体功能调整
            neurons = self.client.query(f"region={region}")[:limit]
            logger.info(f"查询到 {len(neurons)} 个神经元在 {region}")
            return neurons
        except Exception as e:
            logger.error(f"按脑区查询神经元失败: {e}")
            return []
    
    def is_connected(self) -> bool:
        """检查连接状态"""
        return self.client is not None


# 全局数据提供者实例
_data_provider: Optional[NeuroDataProvider] = None


def get_data_provider(datastack: str = "minnie65_public") -> NeuroDataProvider:
    """获取全局数据提供者实例"""
    global _data_provider
    if _data_provider is None:
        _data_provider = NeuroDataProvider(datastack)
    return _data_provider
