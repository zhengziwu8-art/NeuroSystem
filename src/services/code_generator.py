"""
[🟡 扩展] Brian2 仿真代码生成器
重要性: ⭐⭐ (数据层，当前由 FlyWireAgent 延迟调用)
调用方: FlyWireAgent
功能: 根据神经回路数据，使用 Jinja2 模板生成 Brian2 仿真代码
"""
from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime

try:
    from jinja2 import Template, Environment, BaseLoader
    JINJA2_AVAILABLE = True
except ImportError:
    JINJA2_AVAILABLE = False
    Template = None

from .parameter_mapping import SimulationConfig, get_parameter_mapper
from ..utils.config import settings
from ..utils.logger import logger


# Brian2 仿真代码模板
BRIAN2_TEMPLATE = '''"""
Brian2 神经网络仿真脚本
生成时间: {{ generation_time }}
神经元数量: {{ neuron_count }}
连接数量: {{ connection_count }}
仿真时长: {{ duration_ms }} ms
"""

from brian2 import *
import numpy as np
import matplotlib.pyplot as plt

# ── matplotlib 中文显示配置 ──
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 设置随机种子以保证可重复性
np.random.seed({{ random_seed | default(42) }})

# ============ 仿真参数 ============
duration = {{ duration_ms }} * ms
dt_sim = {{ dt_ms }} * ms
defaultclock.dt = dt_sim

{% if model_type == 'izhikevich' %}
defaultclock.units = 1
{% endif %}

# ============ 神经元模型 ============
{% if model_type == 'adex' %}
# AdEx (Adaptive Exponential) 模型
eqs = """
dv/dt = (v_rest - v + delta_T * exp((v - v_threshold) / delta_T) + I) / tau : volt
dw/dt = (a * (v - v_rest) - w) / tau_w : volt
I : volt
tau : second
v_rest : volt
v_threshold : volt
v_reset : volt
delta_T : volt
a : siemens
tau_w : second
w : volt
"""
{% elif model_type == 'izhikevich' %}
# Izhikevich 模型
eqs = """
dv/dt = (0.04*v*v + 5*v + 140 - u + I) / ms : 1
du/dt = a * (b*v - u) / ms : 1
I : 1
a : 1
b : 1
c : 1
d : 1
"""
{% else %}
# LIF (Leaky Integrate-and-Fire) 模型
eqs = """
dv/dt = (v_rest - v + I) / tau : volt
I : volt
tau : second
v_rest : volt
v_threshold : volt
v_reset : volt
"""
{% endif %}

# 创建神经元组
N = {{ neuron_count }}
neurons = NeuronGroup(
    N, 
    eqs,
    threshold='v > v_threshold',
    reset='v = v_reset',
    method='exponential_euler'
)

# 初始化神经元参数
{% for neuron in neurons %}
# 神经元 {{ loop.index0 }} (原始ID: {{ neuron.neuron_id }})
neurons.tau[{{ loop.index0 }}] = {{ neuron.tau }} * ms
neurons.v_rest[{{ loop.index0 }}] = {{ neuron.v_rest }} * mV
neurons.v_threshold[{{ loop.index0 }}] = {{ neuron.v_threshold }} * mV
neurons.v_reset[{{ loop.index0 }}] = {{ neuron.v_reset }} * mV
neurons.v[{{ loop.index0 }}] = {{ neuron.v_rest }} * mV
{% endfor %}

# ============ 突触连接 ============
# 兴奋性突触
exc_synapses = Synapses(
    neurons, neurons,
    'w : volt',
    on_pre='v_post += w'
)
# 抑制性突触
inh_synapses = Synapses(
    neurons, neurons,
    'w : volt',
    on_pre='v_post -= w'
)

# 添加兴奋性连接
exc_connections = [
{% for conn in excitatory_connections %}
    ({{ conn.pre_idx }}, {{ conn.post_idx }}, {{ conn.weight }}),  # 突触数: {{ conn.synapse_count }}
{% endfor %}
]

for pre, post, weight in exc_connections:
    exc_synapses.connect(i=pre, j=post)
    exc_synapses.w[len(exc_synapses.w) - 1] = weight * mV

# 添加抑制性连接
inh_connections = [
{% for conn in inhibitory_connections %}
    ({{ conn.pre_idx }}, {{ conn.post_idx }}, {{ conn.weight }}),  # 突触数: {{ conn.synapse_count }}
{% endfor %}
]

for pre, post, weight in inh_connections:
    inh_synapses.connect(i=pre, j=post)
    inh_synapses.w[len(inh_synapses.w) - 1] = weight * mV

# ============ 输入刺激 ============
# 对输入神经元施加电流刺激
input_indices = {{ input_neurons }}
for idx in input_indices:
    if idx < N:
        neurons.I[idx] = {{ input_current }} * mV

# ============ 记录 ============
# 记录膜电位
state_monitor = StateMonitor(neurons, 'v', record=True)
# 记录脉冲
spike_monitor = SpikeMonitor(neurons)

# ============ 运行仿真 ============
print(f"开始仿真 ({duration/ms:.0f} ms)...")
run(duration, report='text')
print(f"仿真完成! 记录到 {spike_monitor.num_spikes} 个脉冲")

{% set L = 'zh' if chart_language in ('zh', None) else 'en' %}
# ============ 结果可视化 ============
fig, axes = plt.subplots(3, 1, figsize=(12, 10))

# 1. 脉冲栅格图
ax1 = axes[0]
ax1.plot(spike_monitor.t/ms, spike_monitor.i, '.k', markersize=2)
{% if L == 'zh' %}
ax1.set_xlabel('时间 (ms)')
ax1.set_ylabel('神经元索引')
ax1.set_title('脉冲栅格图')
{% else %}
ax1.set_xlabel('Time (ms)')
ax1.set_ylabel('Neuron Index')
ax1.set_title('Raster Plot')
{% endif %}
ax1.set_xlim(0, duration/ms)

# 2. 膜电位轨迹 (显示前5个神经元)
ax2 = axes[1]
for i in range(min(5, N)):
    {% if L == 'zh' %}
    ax2.plot(state_monitor.t/ms, state_monitor.v[i]/mV, label=f'神经元 {i}')
    {% else %}
    ax2.plot(state_monitor.t/ms, state_monitor.v[i]/mV, label=f'Neuron {i}')
    {% endif %}
{% if L == 'zh' %}
ax2.set_xlabel('时间 (ms)')
ax2.set_ylabel('膜电位 (mV)')
ax2.set_title('膜电位轨迹')
{% else %}
ax2.set_xlabel('Time (ms)')
ax2.set_ylabel('Membrane Potential (mV)')
ax2.set_title('Membrane Potential Traces')
{% endif %}
ax2.legend(loc='upper right')
ax2.set_xlim(0, duration/ms)

# 3. 发放率直方图
ax3 = axes[2]
spike_counts = np.bincount(spike_monitor.i, minlength=N)
ax3.bar(range(N), spike_counts)
{% if L == 'zh' %}
ax3.set_xlabel('神经元索引')
ax3.set_ylabel('脉冲数')
ax3.set_title('神经元发放统计')
{% else %}
ax3.set_xlabel('Neuron Index')
ax3.set_ylabel('Spike Count')
ax3.set_title('Spiking Statistics')
{% endif %}

plt.tight_layout()
plt.savefig('simulation_result.png', dpi=150)
plt.show()

{% if L == 'zh' %}
print("\\n=== 仿真统计 ===")
print(f"总脉冲数: {spike_monitor.num_spikes}")
print(f"平均发放率: {spike_monitor.num_spikes / (N * duration/second):.2f} Hz")
print(f"活跃神经元数: {len(np.unique(spike_monitor.i))}/{N}")
{% else %}
print("\\n=== Simulation Statistics ===")
print(f"Total spikes: {spike_monitor.num_spikes}")
print(f"Mean firing rate: {spike_monitor.num_spikes / (N * duration/second):.2f} Hz")
print(f"Active neurons: {len(np.unique(spike_monitor.i))}/{N}")
{% endif %}
'''


class Brian2CodeGenerator:
    """Brian2 代码生成器"""
    
    def __init__(self, template_str: str = None):
        self.template_str = template_str or BRIAN2_TEMPLATE
        
        if JINJA2_AVAILABLE:
            self.template = Template(self.template_str)
        else:
            self.template = None
            logger.warning("Jinja2 未安装，代码生成功能受限")
    
    def generate_code(
        self,
        config: SimulationConfig,
        input_current: float = 15.0,
        model_type: str = "lif",
        random_seed: int = 42,
        chart_language: str = "zh",
    ) -> str:
        """根据仿真配置生成 Brian2 代码"""
        if self.template is None:
            return self._generate_fallback_code(config)
        
        # 创建神经元 ID 到索引的映射
        neuron_id_to_idx = {
            n.neuron_id: idx for idx, n in enumerate(config.neurons)
        }
        
        # 分离兴奋性和抑制性连接
        exc_connections = []
        inh_connections = []
        
        for conn in config.connections:
            pre_idx = neuron_id_to_idx.get(conn.pre_id)
            post_idx = neuron_id_to_idx.get(conn.post_id)
            
            if pre_idx is None or post_idx is None:
                continue
            
            conn_data = {
                "pre_idx": pre_idx,
                "post_idx": post_idx,
                "weight": conn.weight,
                "synapse_count": conn.synapse_count
            }
            
            if conn.is_excitatory:
                exc_connections.append(conn_data)
            else:
                inh_connections.append(conn_data)
        
        # 映射输入神经元索引
        input_neuron_indices = [
            neuron_id_to_idx.get(nid, 0) 
            for nid in config.input_neurons 
            if nid in neuron_id_to_idx
        ]
        if not input_neuron_indices:
            input_neuron_indices = [0]
        
        # 渲染模板
        code = self.template.render(
            generation_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            neuron_count=len(config.neurons),
            connection_count=len(config.connections),
            duration_ms=config.duration_ms,
            dt_ms=config.dt_ms,
            model_type=model_type,
            random_seed=random_seed,
            chart_language=chart_language,
            neurons=config.neurons,
            excitatory_connections=exc_connections,
            inhibitory_connections=inh_connections,
            input_neurons=input_neuron_indices,
            input_current=input_current
        )

        logger.info(f"生成 Brian2 代码: {len(config.neurons)} 神经元, {len(config.connections)} 连接 (模型: {model_type})")
        return code

    def _generate_fallback_code(self, config: SimulationConfig) -> str:
        """在没有 Jinja2 时生成简化代码"""
        code = f'''"""
Brian2 神经网络仿真脚本 (简化版)
神经元数量: {len(config.neurons)}
连接数量: {len(config.connections)}
"""

from brian2 import *
import numpy as np
import matplotlib.pyplot as plt

# ── matplotlib 中文显示配置 ──
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 基本参数
N = {len(config.neurons)}
duration = {config.duration_ms} * ms

# LIF 模型
eqs = """
dv/dt = (-70*mV - v + I) / (10*ms) : volt
I : volt
"""

neurons = NeuronGroup(N, eqs, threshold='v > -50*mV', reset='v = -65*mV', method='exponential_euler')
neurons.v = -70 * mV
neurons.I = 0 * mV

# 输入刺激
neurons.I[0] = 15 * mV

# 记录
spike_mon = SpikeMonitor(neurons)
state_mon = StateMonitor(neurons, 'v', record=True)

# 运行
run(duration)

# 绘图
plt.figure(figsize=(10, 6))
plt.subplot(211)
plt.plot(spike_mon.t/ms, spike_mon.i, '.k')
plt.xlabel('Time (ms)')
plt.ylabel('Neuron index')
plt.subplot(212)
for i in range(min(5, N)):
    plt.plot(state_mon.t/ms, state_mon.v[i]/mV)
plt.xlabel('Time (ms)')
plt.ylabel('Voltage (mV)')
plt.tight_layout()
plt.savefig('simulation_result.png')
plt.show()
'''
        return code
    
    def generate_from_circuit_data(
        self,
        circuit_data: Dict[str, Any],
        duration_ms: float = 1000.0,
        model_type: str = "lif",
        chart_language: str = "zh",
    ) -> str:
        """从环路数据直接生成代码"""
        mapper = get_parameter_mapper()
        center_id = circuit_data.get("center_neuron", 0)
        
        config = mapper.map_connections(circuit_data, center_id)
        config.duration_ms = duration_ms
        
        return self.generate_code(config, model_type=model_type, chart_language=chart_language)
    
    def save_code(self, code: str, filepath: str = None) -> str:
        """保存生成的代码到文件"""
        if filepath is None:
            output_dir = Path(settings.OUTPUT_DIR)
            output_dir.mkdir(parents=True, exist_ok=True)
            filepath = str(output_dir / f"simulation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.py")
        
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding='utf-8')
        
        logger.info(f"代码已保存到: {filepath}")
        return str(path.absolute())


# 全局实例
_code_generator: Optional[Brian2CodeGenerator] = None


def get_code_generator() -> Brian2CodeGenerator:
    """获取代码生成器实例"""
    global _code_generator
    if _code_generator is None:
        _code_generator = Brian2CodeGenerator()
    return _code_generator
