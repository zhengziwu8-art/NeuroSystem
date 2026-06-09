"""Brian2模拟代码生成模板"""
from jinja2 import Template

# Brian2神经元模型模板
BRIAN2_TEMPLATE = """# 使用Brian2进行神经模拟
# 由NeuroSystem自动生成

import brian2 as b2
import numpy as np
import matplotlib.pyplot as plt

# 参数设置
b2.start_scope()

# 神经元参数
neuron_params = {
    'Cm': 1 * b2.ufarad / b2.cm**2,      # 膜电容
    'g_L': 0.1 * b2.msiemens / b2.cm**2,  # 漏导
    'E_L': -70 * b2.mV,                  # 漏反向电位
    'V_th': -50 * b2.mV,                 # 阈值
    'V_reset': -70 * b2.mV,              # 复位电位
    't_refractory': 2 * b2.ms            # 不应期
}

# 突触参数
synapse_params = {{ synapse_params | tojson }}

# 创建神经元群
n_neurons = {{ n_neurons }}
neurons = b2.NeuronGroup(
    n_neurons, 
    '''
    dv/dt = (g_L * (E_L - v) + I) / Cm : volt
    I : amp/meter**2
    ''',
    threshold='v > V_th',
    reset='v = V_reset',
    refractory='t_refractory',
    method='exponential_euler'
)

# 初始化神经元电位
neurons.v = neuron_params['E_L']

# 创建突触连接
{% if connections %}
synapses = b2.Synapses(
    neurons, neurons,
    '''
    w : 1
    dg/dt = -g / tau_decay : siemens/meter**2
    ''',
    on_pre='v_post += w * g_max / area; g += g_max',
    method='exponential_euler'
)

# 设置突触连接
{% for conn in connections %}
synapses.connect(i={{ conn.pre }}, j={{ conn.post }})
synapses.w[{{ loop.index0 }}] = {{ conn.weight }}
{% endfor %}
{% endif %}

# 记录神经元活动
spikemon = b2.SpikeMonitor(neurons)
statemon = b2.StateMonitor(neurons, 'v', record=True)

# 运行仿真
duration = {{ duration }} * b2.ms
b2.run(duration)

# 绘制结果
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))

# 栅栅图
ax1.plot(spikemon.t/b2.ms, spikemon.i, '|k', markersize=8)
ax1.set_xlabel('时间 (ms)')
ax1.set_ylabel('神经元索引')
ax1.set_title('神经元脉冲活动')
ax1.set_ylim(-0.5, n_neurons - 0.5)

# 膜电位
for i in range(min(5, n_neurons)):
    ax2.plot(statemon.t/b2.ms, statemon.v[i]/b2.mV, label=f'Neuron {i}')
ax2.set_xlabel('时间 (ms)')
ax2.set_ylabel('膜电位 (mV)')
ax2.set_title('膜电位时间序列')
ax2.legend()
ax2.grid(True)

plt.tight_layout()
plt.savefig('brian2_simulation_result.png', dpi=150)
plt.show()

print(f"仿真完成!")
print(f"总脉冲数: {len(spikemon)}")
print(f"平均脉冲率: {len(spikemon) / duration / n_neurons:.2f} Hz")
"""

# 最小化模板
MINIMAL_TEMPLATE = """import brian2 as b2

b2.start_scope()

# 基本参数
n_neurons = {{ n_neurons }}
duration = {{ duration }} * b2.ms

# 创建神经元
neurons = b2.NeuronGroup(
    n_neurons,
    'dv/dt = -v / (10*b2.ms) : 1',
    threshold='v > 1',
    reset='v = 0',
    method='exponential_euler'
)

neurons.v = 'rand()'

# 监视器
spikemon = b2.SpikeMonitor(neurons)
b2.run(duration)

print(f"脉冲数: {len(spikemon)}")
"""

templates = {
    'full': BRIAN2_TEMPLATE,
    'minimal': MINIMAL_TEMPLATE
}


def get_template(name: str = 'full') -> Template:
    """获取模板"""
    template_str = templates.get(name, BRIAN2_TEMPLATE)
    return Template(template_str)
