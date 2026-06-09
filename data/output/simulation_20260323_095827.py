"""
Brian2 神经网络仿真脚本
生成时间: 2026-03-23 09:58:27
神经元数量: 10
连接数量: 33
仿真时长: 1000 ms
"""

from brian2 import *
import numpy as np
import matplotlib.pyplot as plt

# 设置随机种子以保证可重复性
np.random.seed(42)

# ============ 仿真参数 ============
duration = 1000 * ms
dt_sim = 0.1 * ms
defaultclock.dt = dt_sim

# ============ 神经元模型 ============
# LIF (Leaky Integrate-and-Fire) 模型
eqs = """
dv/dt = (v_rest - v + I) / tau : volt
I : volt
tau : second
v_rest : volt
v_threshold : volt
v_reset : volt
"""

# 创建神经元组
N = 10
neurons = NeuronGroup(
    N, 
    eqs,
    threshold='v > v_threshold',
    reset='v = v_reset',
    method='euler'
)

# 初始化神经元参数

# 神经元 0 (原始ID: 0)
neurons.tau[0] = 9.814714352097663 * ms
neurons.v_rest[0] = -70.0 * mV
neurons.v_threshold[0] = -50.0 * mV
neurons.v_reset[0] = -65.0 * mV
neurons.v[0] = -70.0 * mV

# 神经元 1 (原始ID: 1)
neurons.tau[1] = 8.657945812822614 * ms
neurons.v_rest[1] = -70.0 * mV
neurons.v_threshold[1] = -50.0 * mV
neurons.v_reset[1] = -65.0 * mV
neurons.v[1] = -70.0 * mV

# 神经元 2 (原始ID: 2)
neurons.tau[2] = 8.792526929749119 * ms
neurons.v_rest[2] = -70.0 * mV
neurons.v_threshold[2] = -50.0 * mV
neurons.v_reset[2] = -65.0 * mV
neurons.v[2] = -70.0 * mV

# 神经元 3 (原始ID: 3)
neurons.tau[3] = 8.363398621157863 * ms
neurons.v_rest[3] = -70.0 * mV
neurons.v_threshold[3] = -50.0 * mV
neurons.v_reset[3] = -65.0 * mV
neurons.v[3] = -70.0 * mV

# 神经元 4 (原始ID: 4)
neurons.tau[4] = 8.583289831370172 * ms
neurons.v_rest[4] = -70.0 * mV
neurons.v_threshold[4] = -50.0 * mV
neurons.v_reset[4] = -65.0 * mV
neurons.v[4] = -70.0 * mV

# 神经元 5 (原始ID: 5)
neurons.tau[5] = 9.061317421948278 * ms
neurons.v_rest[5] = -70.0 * mV
neurons.v_threshold[5] = -50.0 * mV
neurons.v_reset[5] = -65.0 * mV
neurons.v[5] = -70.0 * mV

# 神经元 6 (原始ID: 6)
neurons.tau[6] = 11.813401491452552 * ms
neurons.v_rest[6] = -70.0 * mV
neurons.v_threshold[6] = -50.0 * mV
neurons.v_reset[6] = -65.0 * mV
neurons.v[6] = -70.0 * mV

# 神经元 7 (原始ID: 7)
neurons.tau[7] = 9.718092635971605 * ms
neurons.v_rest[7] = -70.0 * mV
neurons.v_threshold[7] = -50.0 * mV
neurons.v_reset[7] = -65.0 * mV
neurons.v[7] = -70.0 * mV

# 神经元 8 (原始ID: 8)
neurons.tau[8] = 8.632891851012218 * ms
neurons.v_rest[8] = -70.0 * mV
neurons.v_threshold[8] = -50.0 * mV
neurons.v_reset[8] = -65.0 * mV
neurons.v[8] = -70.0 * mV

# 神经元 9 (原始ID: 9)
neurons.tau[9] = 9.29577125607417 * ms
neurons.v_rest[9] = -70.0 * mV
neurons.v_threshold[9] = -50.0 * mV
neurons.v_reset[9] = -65.0 * mV
neurons.v[9] = -70.0 * mV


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

    (0, 2, 0.5965650114176372),  # 突触数: 0

    (1, 3, 0.24471115230701407),  # 突触数: 0

    (1, 7, 0.6962260078454457),  # 突触数: 0

    (2, 0, 0.8048261357424902),  # 突触数: 0

    (2, 3, 0.3485451391217544),  # 突触数: 0

    (2, 7, 0.3711991502845205),  # 突触数: 0

    (3, 2, 0.7491147867374763),  # 突触数: 0

    (4, 0, 0.9105152720309146),  # 突触数: 0

    (4, 5, 0.30044704208254847),  # 突触数: 0

    (4, 7, 0.39461795420323487),  # 突触数: 0

    (6, 0, 0.8676802329382438),  # 突触数: 0

    (6, 1, 0.4838010938806105),  # 突触数: 0

    (6, 2, 0.683277971812593),  # 突触数: 0

    (7, 0, 0.3505724905249921),  # 突触数: 0

    (7, 3, 0.44115325904736163),  # 突触数: 0

    (7, 4, 0.6670504537459174),  # 突触数: 0

    (7, 5, 0.6435339634403043),  # 突触数: 0

    (8, 0, 0.4202427848259934),  # 突触数: 0

    (8, 2, 0.33511884350510707),  # 突触数: 0

    (8, 3, 0.6835099752965306),  # 突触数: 0

    (8, 4, 0.3066424100926686),  # 突触数: 0

    (8, 6, 0.7640301295006566),  # 突触数: 0

    (9, 1, 0.7481611222300286),  # 突触数: 0

    (9, 5, 0.9492884505850432),  # 突触数: 0

    (9, 6, 0.4554531988904072),  # 突触数: 0

    (9, 7, 0.19550410363900717),  # 突触数: 0

    (9, 8, 0.43626916046510167),  # 突触数: 0

]

for pre, post, weight in exc_connections:
    exc_synapses.connect(i=pre, j=post)
    exc_synapses.w[len(exc_synapses.w) - 1] = weight * mV

# 添加抑制性连接
inh_connections = [

    (1, 2, 0.42112961186757614),  # 突触数: 0

    (3, 7, 0.9144665794655202),  # 突触数: 0

    (4, 9, 0.450325668790777),  # 突触数: 0

    (5, 6, 0.5759297911239006),  # 突触数: 0

    (7, 2, 0.4671495887044628),  # 突触数: 0

    (7, 6, 0.47801303573835063),  # 突触数: 0

]

for pre, post, weight in inh_connections:
    inh_synapses.connect(i=pre, j=post)
    inh_synapses.w[len(inh_synapses.w) - 1] = weight * mV

# ============ 输入刺激 ============
# 对输入神经元施加电流刺激
input_indices = [0, 1, 2]
for idx in input_indices:
    if idx < N:
        neurons.I[idx] = 15.0 * mV

# ============ 记录 ============
# 记录膜电位
state_monitor = StateMonitor(neurons, 'v', record=True)
# 记录脉冲
spike_monitor = SpikeMonitor(neurons)

# ============ 运行仿真 ============
print(f"开始仿真 ({duration/ms:.0f} ms)...")
run(duration, report='text')
print(f"仿真完成! 记录到 {spike_monitor.num_spikes} 个脉冲")

# ============ 结果可视化 ============
fig, axes = plt.subplots(3, 1, figsize=(12, 10))

# 1. 脉冲栅格图
ax1 = axes[0]
ax1.plot(spike_monitor.t/ms, spike_monitor.i, '.k', markersize=2)
ax1.set_xlabel('时间 (ms)')
ax1.set_ylabel('神经元索引')
ax1.set_title('脉冲栅格图')
ax1.set_xlim(0, duration/ms)

# 2. 膜电位轨迹 (显示前5个神经元)
ax2 = axes[1]
for i in range(min(5, N)):
    ax2.plot(state_monitor.t/ms, state_monitor.v[i]/mV, label=f'神经元 {i}')
ax2.set_xlabel('时间 (ms)')
ax2.set_ylabel('膜电位 (mV)')
ax2.set_title('膜电位轨迹')
ax2.legend(loc='upper right')
ax2.set_xlim(0, duration/ms)

# 3. 发放率直方图
ax3 = axes[2]
spike_counts = np.bincount(spike_monitor.i, minlength=N)
ax3.bar(range(N), spike_counts)
ax3.set_xlabel('神经元索引')
ax3.set_ylabel('脉冲数')
ax3.set_title('神经元发放统计')

plt.tight_layout()
plt.savefig('simulation_result.png', dpi=150)
plt.show()

# ============ 统计输出 ============
print("\n=== 仿真统计 ===")
print(f"总脉冲数: {spike_monitor.num_spikes}")
print(f"平均发放率: {spike_monitor.num_spikes / (N * duration/second):.2f} Hz")
print(f"活跃神经元数: {len(np.unique(spike_monitor.i))}/{N}")