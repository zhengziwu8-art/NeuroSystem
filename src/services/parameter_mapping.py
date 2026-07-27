"""
[🟢 工具] 参数映射与转换服务
重要性: ⭐ (辅助工具)
调用方: code_generator
功能: 提供 SimulationConfig 数据类和参数映射器，供 code_generator 使用
"""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum

from ..utils.config import settings
from ..utils.logger import logger


class NeurotransmitterType(Enum):
    """神经递质类型"""
    EXCITATORY = "excitatory"   # 兴奋性：ACH, GLUT, HIS
    INHIBITORY = "inhibitory"   # 抑制性：GABA, TAUR
    MODULATORY = "modulatory"   # 调质性：SER, DOP, OCT, TYR, 及所有神经肽


@dataclass
class NeuronParameters:
    """神经元参数 — 支持生物多样性"""
    neuron_id: int
    tau: float = None
    v_rest: float = None
    v_threshold: float = None
    v_reset: float = None
    neuron_type: str = "LIF"
    # ── 生物多样性标记 ──
    nt_type: Optional[str] = None      # 递质类型（影响兴奋/抑制特性）
    is_input: bool = False              # 是否为输入神经元
    
    def __post_init__(self):
        import numpy as np
        
        # ── tau：膜时间常数 ──
        # 不同神经元类型的 tau 差异很大（真实范围: 5–50 ms）
        if self.tau is None:
            base_tau = settings.DEFAULT_TAU
            # 抑制性神经元通常有更长的膜时间常数
            if self.nt_type and self.nt_type.upper() in ("GABA", "TAUR"):
                base_tau *= 1.5
            # 加入 ±30% 的生物变异
            self.tau = base_tau * np.random.uniform(0.7, 1.3)
        
        # ── v_rest：静息电位 ──
        # 真实范围: -80 to -55 mV（不同神经元类型差异显著）
        if self.v_rest is None:
            base_rest = settings.DEFAULT_V_REST
            # 输入神经元静息电位略高（更易兴奋）
            if self.is_input:
                base_rest += np.random.uniform(2, 5)
            self.v_rest = base_rest + np.random.uniform(-3, 3)
        
        # ── v_threshold：阈值电位 ──
        if self.v_threshold is None:
            base_thr = settings.DEFAULT_V_THRESHOLD
            # 阈值在 ±4 mV 范围内波动（真实神经元有差异）
            self.v_threshold = base_thr + np.random.uniform(-4, 2)
        
        # ── v_reset：重置电位 ──
        if self.v_reset is None:
            base_reset = settings.DEFAULT_V_RESET
            self.v_reset = base_reset + np.random.uniform(-2, 2)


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
        self.synapse_weight_scale = synapse_weight_scale or settings.SYNAPSE_SCALING_FACTOR
        self.default_tau = default_tau or settings.DEFAULT_TAU
        self.default_delay = default_delay
        
        # 神经递质类型映射（覆盖全部 31 种已知的果蝇递质）
        # 参考：docs/task_rules.md + 神经科学文献
        self.nt_type_mapping = {
            # ── 经典小分子递质 ──
            "ACH":  NeurotransmitterType.EXCITATORY,   # 乙酰胆碱 — 果蝇中主要为兴奋性
            "GLUT": NeurotransmitterType.EXCITATORY,   # 谷氨酸 — 兴奋性
            "GLU":  NeurotransmitterType.EXCITATORY,   # GLUT 别名
            "GABA": NeurotransmitterType.INHIBITORY,   # γ-氨基丁酸 — 主要抑制性递质
            "HIS":  NeurotransmitterType.EXCITATORY,   # 组胺 — 果蝇感光细胞中为兴奋性
            "TAUR": NeurotransmitterType.INHIBITORY,   # 牛磺酸 — 抑制性
            # ── 生物胺类（调质性）──
            "SER":  NeurotransmitterType.MODULATORY,   # 5-羟色胺
            "DOP":  NeurotransmitterType.MODULATORY,   # 多巴胺
            "OCT":  NeurotransmitterType.MODULATORY,   # 章鱼胺
            "TYR":  NeurotransmitterType.MODULATORY,   # 酪胺
            # ── 神经肽类（全部为调质性）──
            "ALLAT": NeurotransmitterType.MODULATORY,    # 咽侧体抑制素
            "BURS":  NeurotransmitterType.MODULATORY,    #  bursicon
            "CCAP":  NeurotransmitterType.MODULATORY,    # 甲壳类心活性肽
            "CRZL":  NeurotransmitterType.MODULATORY,    # corazonin
            "DH":    NeurotransmitterType.MODULATORY,    # 利尿激素
            "EH":    NeurotransmitterType.MODULATORY,    # 蜕皮激素
            "ETH":   NeurotransmitterType.MODULATORY,    # 蜕皮触发激素
            "FMRF":  NeurotransmitterType.MODULATORY,    # FMRFamide
            "ILP":   NeurotransmitterType.MODULATORY,    # 胰岛素样肽
            "MIP":   NeurotransmitterType.MODULATORY,    # 肌抑制肽
            "MS":    NeurotransmitterType.MODULATORY,    # myosuppressin
            "NPF":   NeurotransmitterType.MODULATORY,    # 神经肽F
            "OK":    NeurotransmitterType.MODULATORY,    # orcokinin
            "PK":    NeurotransmitterType.MODULATORY,    # pyrokinin
            "PROC":  NeurotransmitterType.MODULATORY,    # proctolin
            "PTTH":  NeurotransmitterType.MODULATORY,    # 前胸腺向性激素
            "PYRO":  NeurotransmitterType.MODULATORY,    # pyrokinin 别名
            "RPSP":  NeurotransmitterType.MODULATORY,    # RYamide
            "SIF":   NeurotransmitterType.MODULATORY,    # SIFamide
            "SP":    NeurotransmitterType.MODULATORY,    # short neuropeptide
            "TK":    NeurotransmitterType.MODULATORY,    # tachykinin
            "TRISSIN": NeurotransmitterType.MODULATORY,  # trissin
        }
    
    def map_synapse_count_to_weight(
        self, 
        synapse_count: int,
        nt_type: Optional[str] = None
    ) -> float:
        """将突触计数映射为连接权重。
        
        规则：
        - 兴奋性：正权重，缩放因子不变
        - 抑制性：负权重（取绝对值后加负号）
        - 调质性：正权重但减半（调质作用弱于经典递质）
        - 未知类型：按兴奋性处理（保守策略，避免漏掉信号）
        """
        base_weight = synapse_count * self.synapse_weight_scale
        
        nt_category = self._get_nt_category(nt_type)
        if nt_category == NeurotransmitterType.INHIBITORY:
            return -abs(base_weight)
        elif nt_category == NeurotransmitterType.MODULATORY:
            return base_weight * 0.5  # 调质权重减半
        
        return base_weight  # 兴奋性或未知
    
    def _get_nt_category(self, nt_type: Optional[str]) -> NeurotransmitterType:
        """获取神经递质类别，未匹配的类型默认为兴奋性"""
        if nt_type is None:
            return NeurotransmitterType.EXCITATORY  # 未知→保守按兴奋性处理
        
        nt_upper = nt_type.upper()
        return self.nt_type_mapping.get(nt_upper, NeurotransmitterType.EXCITATORY)
    
    def map_connections(
        self,
        circuit_data: Dict[str, Any],
        center_id: int
    ) -> SimulationConfig:
        """将环路数据映射为仿真配置"""
        config = SimulationConfig()
        # 保留 FlyWire 返回顺序，避免 set 迭代顺序让生成结果漂移。
        neuron_ids = [center_id]

        def remember_neuron(neuron_id: int) -> None:
            if neuron_id not in neuron_ids:
                neuron_ids.append(neuron_id)
        
        for conn_data in circuit_data.get("upstream", []):
            partner_id = conn_data["partner_id"]
            synapse_count = conn_data["synapse_count"]
            nt_type = conn_data.get("nt_type")
            
            remember_neuron(partner_id)
            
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
            
            remember_neuron(partner_id)
            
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
        
        # ── 构建神经元参数（带递质类型和生物多样性）──
        neuron_nt_map: Dict[int, Optional[str]] = {}
        neuron_is_input: Dict[int, bool] = {}
        
        # 中心神经元
        center_nt = None
        for conn_data in circuit_data.get("upstream", []) + circuit_data.get("downstream", []):
            if conn_data.get("partner_id") == center_id:
                center_nt = conn_data.get("nt_type") or center_nt
        neuron_nt_map[center_id] = center_nt
        neuron_is_input[center_id] = False
        
        # 上游伙伴 → 输入神经元
        upstream_ids = [c["partner_id"] for c in circuit_data.get("upstream", [])]
        for conn_data in circuit_data.get("upstream", []):
            pid = conn_data["partner_id"]
            neuron_nt_map[pid] = conn_data.get("nt_type")
            neuron_is_input[pid] = True  # 上游 = 向中心神经元输入信号
        
        # 下游伙伴 → 输出神经元
        downstream_ids = [c["partner_id"] for c in circuit_data.get("downstream", [])]
        for conn_data in circuit_data.get("downstream", []):
            pid = conn_data["partner_id"]
            if pid not in neuron_nt_map:
                neuron_nt_map[pid] = conn_data.get("nt_type")
                neuron_is_input[pid] = False
        
        # 同一个 circuit_data 每次映射应得到完全一致的参数，便于复现实验。
        import numpy as np
        rng = np.random.default_rng(center_id % (2 ** 32))
        for nid in neuron_ids:
            nt_type = neuron_nt_map.get(nid)
            is_input = neuron_is_input.get(nid, False)
            base_tau = self.default_tau * (1.5 if nt_type and nt_type.upper() in ("GABA", "TAUR") else 1.0)
            base_rest = settings.DEFAULT_V_REST + (rng.uniform(2, 5) if is_input else 0)
            neuron = NeuronParameters(
                neuron_id=nid,
                tau=float(base_tau * rng.uniform(0.7, 1.3)),
                v_rest=float(base_rest + rng.uniform(-3, 3)),
                v_threshold=float(settings.DEFAULT_V_THRESHOLD + rng.uniform(-4, 2)),
                v_reset=float(settings.DEFAULT_V_RESET + rng.uniform(-2, 2)),
                nt_type=nt_type,
                is_input=is_input,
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
        duration_ms: float = 1000.0,
        random_seed: int = 42,
    ) -> SimulationConfig:
        """创建简单的仿真配置（用于测试）"""
        import numpy as np
        
        if neuron_count < 1:
            raise ValueError("neuron_count 必须至少为 1")
        if not 0 <= connection_probability <= 1:
            raise ValueError("connection_probability 必须在 0 到 1 之间")
        rng = np.random.default_rng(random_seed)
        config = SimulationConfig(duration_ms=duration_ms)
        
        for i in range(neuron_count):
            neuron = NeuronParameters(
                neuron_id=i,
                tau=float(self.default_tau + rng.uniform(-2, 2)),
                v_rest=float(settings.DEFAULT_V_REST + rng.uniform(-3, 3)),
                v_threshold=float(settings.DEFAULT_V_THRESHOLD + rng.uniform(-4, 2)),
                v_reset=float(settings.DEFAULT_V_RESET + rng.uniform(-2, 2)),
            )
            config.neurons.append(neuron)
        
        for i in range(neuron_count):
            for j in range(neuron_count):
                if i != j and rng.random() < connection_probability:
                    weight = rng.uniform(0.1, 2.0) * self.synapse_weight_scale
                    is_excitatory = rng.random() > 0.2
                    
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
