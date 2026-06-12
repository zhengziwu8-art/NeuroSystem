"""
[🟢 工具] 参数映射与转换服务
重要性: ⭐ (辅助工具)
调用方: code_generator
功能: 提供 SimulationConfig 数据类和参数映射器，供 code_generator 使用
"""
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum

from ..utils.config import settings

logger = logging.getLogger(__name__)


class NeurotransmitterType(Enum):
    """神经递质类型"""
    EXCITATORY = "excitatory"
    INHIBITORY = "inhibitory"
    UNKNOWN = "unknown"


@dataclass
class NeuronParameters:
    """神经元参数"""
    neuron_id: int
    tau: float = None
    v_rest: float = None
    v_threshold: float = None
    v_reset: float = None
    neuron_type: str = "LIF"
    
    def __post_init__(self):
        if self.tau is None:
            self.tau = settings.DEFAULT_TAU
        if self.v_rest is None:
            self.v_rest = settings.DEFAULT_V_REST
        if self.v_threshold is None:
            self.v_threshold = settings.DEFAULT_V_THRESHOLD
        if self.v_reset is None:
            self.v_reset = settings.DEFAULT_V_RESET


@dataclass
class MappedConnection:
    """映射后的连接参数"""
    pre_id: int
    post_id: int
    weight: float
    delay: float = 1.0
    synapse_count: int = 0
    nt_type: Optional[str] = None
    is_excitatory: bool = True


@dataclass
class SimulationConfig:
    """仿真配置"""
    neurons: List[NeuronParameters] = field(default_factory=list)
    connections: List[MappedConnection] = field(default_factory=list)
    duration_ms: float = 1000.0
    dt_ms: float = 0.1
    input_neurons: List[int] = field(default_factory=list)
    output_neurons: List[int] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "neurons": [
                {
                    "neuron_id": n.neuron_id,
                    "tau": n.tau,
                    "v_rest": n.v_rest,
                    "v_threshold": n.v_threshold,
                    "v_reset": n.v_reset,
                    "neuron_type": n.neuron_type
                }
                for n in self.neurons
            ],
            "connections": [
                {
                    "pre_id": c.pre_id,
                    "post_id": c.post_id,
                    "weight": c.weight,
                    "delay": c.delay,
                    "synapse_count": c.synapse_count,
                    "is_excitatory": c.is_excitatory
                }
                for c in self.connections
            ],
            "duration_ms": self.duration_ms,
            "dt_ms": self.dt_ms,
            "input_neurons": self.input_neurons,
            "output_neurons": self.output_neurons
        }


class ParameterMapper:
    """参数映射器 - 将 FlyWire 数据转换为仿真参数"""
    
    def __init__(
        self,
        synapse_weight_scale: float = None,
        default_tau: float = None,
        default_delay: float = 1.0
    ):
        self.synapse_weight_scale = synapse_weight_scale or settings.SYNAPSE_WEIGHT_SCALE
        self.default_tau = default_tau or settings.DEFAULT_TAU
        self.default_delay = default_delay
        
        # 神经递质类型映射
        self.nt_type_mapping = {
            "ACH": NeurotransmitterType.EXCITATORY,
            "GLUT": NeurotransmitterType.EXCITATORY,
            "GABA": NeurotransmitterType.INHIBITORY,
            "GLU": NeurotransmitterType.EXCITATORY,
        }
    
    def map_synapse_count_to_weight(
        self, 
        synapse_count: int,
        nt_type: Optional[str] = None
    ) -> float:
        """将突触计数映射为连接权重"""
        base_weight = synapse_count * self.synapse_weight_scale
        
        nt_category = self._get_nt_category(nt_type)
        if nt_category == NeurotransmitterType.INHIBITORY:
            return -abs(base_weight)
        
        return base_weight
    
    def _get_nt_category(self, nt_type: Optional[str]) -> NeurotransmitterType:
        """获取神经递质类别"""
        if nt_type is None:
            return NeurotransmitterType.UNKNOWN
        
        nt_upper = nt_type.upper()
        return self.nt_type_mapping.get(nt_upper, NeurotransmitterType.UNKNOWN)
    
    def map_connections(
        self,
        circuit_data: Dict[str, Any],
        center_id: int
    ) -> SimulationConfig:
        """将环路数据映射为仿真配置"""
        config = SimulationConfig()
        neuron_ids = set()
        
        neuron_ids.add(center_id)
        
        for conn_data in circuit_data.get("upstream", []):
            partner_id = conn_data["partner_id"]
            synapse_count = conn_data["synapse_count"]
            nt_type = conn_data.get("nt_type")
            
            neuron_ids.add(partner_id)
            
            weight = self.map_synapse_count_to_weight(synapse_count, nt_type)
            is_excitatory = weight > 0
            
            connection = MappedConnection(
                pre_id=partner_id,
                post_id=center_id,
                weight=abs(weight),
                delay=self.default_delay,
                synapse_count=synapse_count,
                nt_type=nt_type,
                is_excitatory=is_excitatory
            )
            config.connections.append(connection)
        
        for conn_data in circuit_data.get("downstream", []):
            partner_id = conn_data["partner_id"]
            synapse_count = conn_data["synapse_count"]
            nt_type = conn_data.get("nt_type")
            
            neuron_ids.add(partner_id)
            
            weight = self.map_synapse_count_to_weight(synapse_count, nt_type)
            is_excitatory = weight > 0
            
            connection = MappedConnection(
                pre_id=center_id,
                post_id=partner_id,
                weight=abs(weight),
                delay=self.default_delay,
                synapse_count=synapse_count,
                nt_type=nt_type,
                is_excitatory=is_excitatory
            )
            config.connections.append(connection)
        
        for nid in neuron_ids:
            neuron = NeuronParameters(
                neuron_id=nid,
                tau=self.default_tau
            )
            config.neurons.append(neuron)
        
        upstream_ids = [c["partner_id"] for c in circuit_data.get("upstream", [])]
        downstream_ids = [c["partner_id"] for c in circuit_data.get("downstream", [])]
        
        config.input_neurons = upstream_ids[:5] if upstream_ids else [center_id]
        config.output_neurons = downstream_ids[:5] if downstream_ids else [center_id]
        
        logger.info(
            f"映射完成: {len(config.neurons)} 个神经元, "
            f"{len(config.connections)} 个连接"
        )
        
        return config
    
    def create_simple_config(
        self,
        neuron_count: int = 10,
        connection_probability: float = 0.3,
        duration_ms: float = 1000.0
    ) -> SimulationConfig:
        """创建简单的仿真配置（用于测试）"""
        import numpy as np
        
        config = SimulationConfig(duration_ms=duration_ms)
        
        for i in range(neuron_count):
            neuron = NeuronParameters(
                neuron_id=i,
                tau=self.default_tau + np.random.uniform(-2, 2)
            )
            config.neurons.append(neuron)
        
        for i in range(neuron_count):
            for j in range(neuron_count):
                if i != j and np.random.random() < connection_probability:
                    weight = np.random.uniform(0.1, 2.0) * self.synapse_weight_scale
                    is_excitatory = np.random.random() > 0.2
                    
                    connection = MappedConnection(
                        pre_id=i,
                        post_id=j,
                        weight=weight,
                        delay=self.default_delay,
                        is_excitatory=is_excitatory
                    )
                    config.connections.append(connection)
        
        config.input_neurons = list(range(min(3, neuron_count)))
        config.output_neurons = list(range(max(0, neuron_count - 3), neuron_count))
        
        return config


# 全局实例
_parameter_mapper: Optional[ParameterMapper] = None


def get_parameter_mapper() -> ParameterMapper:
    """获取参数映射器实例"""
    global _parameter_mapper
    if _parameter_mapper is None:
        _parameter_mapper = ParameterMapper()
    return _parameter_mapper
