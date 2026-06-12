"""
[⚪ 遗留] 突触参数转换器（注意：文件名 misnamed 为 embeddings.py）
重要性: ⭐ (遗留代码，未被任何活跃模块调用)
调用方: 无
说明: 文件名误导 — 实际包含 SynapseParameterConverter 类，将突触大小映射为电导率。未被任何活跃模块调用
"""
from typing import Dict, Any
import numpy as np
from ..utils.logger import logger


class SynapseParameterConverter:
    """突触参数转换器"""
    
    # 突触大小到电导率的转换系数 (经验值)
    CONDUCTANCE_SCALE = 0.05  # uS per nm²
    
    # 不同神经递质的反向电位
    REVERSAL_POTENTIALS = {
        "glutamate": 0,  # 兴奋性
        "gaba": -70,     # 抑制性
        "acetylcholine": 0,
        "dopamine": 0,
        "serotonin": 0,
        "norepinephrine": 0
    }
    
    # 默认参数
    DEFAULT_TAU_DECAY = 5.0  # ms
    DEFAULT_TAU_RISE = 0.5   # ms
    
    @staticmethod
    def synapse_size_to_conductance(size: float, neurotransmitter: str = "glutamate") -> float:
        """将突触大小转换为电导率
        
        Args:
            size: 突触大小 (nm²)
            neurotransmitter: 神经递质类型
            
        Returns:
            电导率 (uS)
        """
        # 基础电导率
        conductance = size * SynapseParameterConverter.CONDUCTANCE_SCALE
        
        # 根据神经递质类型调整
        neurotransmitter = neurotransmitter.lower()
        if neurotransmitter == "gaba":
            conductance *= 0.8  # GABA突触通常更小
        elif neurotransmitter == "glutamate":
            conductance *= 1.0
        
        return max(0.01, conductance)  # 最小值0.01 uS
    
    @staticmethod
    def get_reversal_potential(neurotransmitter: str) -> float:
        """获取反向电位
        
        Args:
            neurotransmitter: 神经递质类型
            
        Returns:
            反向电位 (mV)
        """
        return SynapseParameterConverter.REVERSAL_POTENTIALS.get(
            neurotransmitter.lower(), 0
        )
    
    @staticmethod
    def create_synapse_params(
        synapse_data: Dict[str, Any],
        neurotransmitter: str = "glutamate"
    ) -> Dict[str, float]:
        """创建Brian2仿真的突触参数
        
        Args:
            synapse_data: 突触数据字典
            neurotransmitter: 神经递质类型
            
        Returns:
            Brian2参数字典
        """
        size = synapse_data.get("size", 100)
        
        params = {
            "g_max": SynapseParameterConverter.synapse_size_to_conductance(size, neurotransmitter),
            "E_rev": SynapseParameterConverter.get_reversal_potential(neurotransmitter),
            "tau_decay": SynapseParameterConverter.DEFAULT_TAU_DECAY,
            "tau_rise": SynapseParameterConverter.DEFAULT_TAU_RISE,
            "delay": 1.0  # ms
        }
        
        logger.debug(f"突触参数: {params}")
        return params
    
    @staticmethod
    def batch_convert_synapses(
        synapses: list,
        neurotransmitter_map: Dict[int, str] = None
    ) -> Dict[int, Dict[str, float]]:
        """批量转换突触参数
        
        Args:
            synapses: 突触列表
            neurotransmitter_map: 神经元ID到神经递质类型的映射
            
        Returns:
            突触ID到参数的映射
        """
        result = {}
        for i, synapse in enumerate(synapses):
            neurotransmitter = "glutamate"
            if neurotransmitter_map and synapse.get("post_neuron") in neurotransmitter_map:
                neurotransmitter = neurotransmitter_map[synapse.get("post_neuron")]
            
            result[i] = SynapseParameterConverter.create_synapse_params(
                synapse, neurotransmitter
            )
        
        return result
