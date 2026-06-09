"""
Brian2 神经网络仿真脚本
生成时间: 2026-01-25 18:08:52
神经元数量: 10
连接数量: 27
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
neurons.tau[0] = 8.39470887915697 * ms
neurons.v_rest[0] = -70.0 * mV
neurons.v_threshold[0] = -50.0 * mV
neurons.v_reset[0] = -65.0 * mV
neurons.v[0] = -70.0 * mV

# 神经元 1 (原始ID: 1)
neurons.tau[1] = 9.989741121071003 * ms
neurons.v_rest[1] = -70.0 * mV
neurons.v_threshold[1] = -50.0 * mV
neurons.v_reset[1] = -65.0 * mV
neurons.v[1] = -70.0 * mV

# 神经元 2 (原始ID: 2)
neurons.tau[2] = 10.430473868507502 * ms
neurons.v_rest[2] = -70.0 * mV
neurons.v_threshold[2] = -50.0 * mV
neurons.v_reset[2] = -65.0 * mV
neurons.v[2] = -70.0 * mV

# 神经元 3 (原始ID: 3)
neurons.tau[3] = 10.546371644786362 * ms
neurons.v_rest[3] = -70.0 * mV
neurons.v_threshold[3] = -50.0 * mV
neurons.v_reset[3] = -65.0 * mV
neurons.v[3] = -70.0 * mV

# 神经元 4 (原始ID: 4)
neurons.tau[4] = 8.23242147660142 * ms
neurons.v_rest[4] = -70.0 * mV
neurons.v_threshold[4] = -50.0 * mV
neurons.v_reset[4] = -65.0 * mV
neurons.v[4] = -70.0 * mV

# 神经元 5 (原始ID: 5)
neurons.tau[5] = 9.288405916937165 * ms
neurons.v_rest[5] = -70.0 * mV
neurons.v_threshold[5] = -50.0 * mV
neurons.v_reset[5] = -65.0 * mV
neurons.v[5] = -70.0 * mV

# 神经元 6 (原始ID: 6)
neurons.tau[6] = 9.009949494129932 * ms
neurons.v_rest[6] = -70.0 * mV
neurons.v_threshold[6] = -50.0 * mV
neurons.v_reset[6] = -65.0 * mV
neurons.v[6] = -70.0 * mV

# 神经元 7 (原始ID: 7)
neurons.tau[7] = 11.61682096717986 * ms
neurons.v_rest[7] = -70.0 * mV
neurons.v_threshold[7] = -50.0 * mV
neurons.v_reset[7] = -65.0 * mV
neurons.v[7] = -70.0 * mV

# 神经元 8 (原始ID: 8)
neurons.tau[8] = 8.835811077666941 * ms
neurons.v_rest[8] = -70.0 * mV
neurons.v_threshold[8] = -50.0 * mV
neurons.v_reset[8] = -65.0 * mV
neurons.v[8] = -70.0 * mV

# 神经元 9 (原始ID: 9)
neurons.tau[9] = 11.821868301133616 * ms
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

    (0, 6, 0.8264786696496544),  # 突触数: 0

    (0, 9, 0.48429401477860845),  # 突触数: 0

    (1, 2, 0.15576648752955322),  # 突触数: 0

    (1, 6, 0.9917329032103865),  # 突触数: 0

    (1, 7, 0.7477839506587304),  # 突触数: 0

    (1, 8, 0.7821139297555987),  # 突触数: 0

    (2, 0, 0.7568956927194407),  # 突触数: 0

    (2, 6, 0.6807188968090065),  # 突触数: 0

    (3, 1, 0.9852236427298064),  # 突触数: 0

    (5, 3, 0.6444288929932804),  # 突触数: 0

    (5, 4, 0.1632526910308078),  # 突触数: 0

    (6, 5, 0.36118011577712966),  # 突触数: 0

    (6, 9, 0.37107293227867627),  # 突触数: 0

    (7, 5, 0.10859238680161763),  # 突触数: 0

    (7, 9, 0.49855341086125265),  # 突触数: 0

    (8, 0, 0.19492484830447832),  # 突触数: 0

    (8, 3, 0.6034492857769546),  # 突触数: 0

    (9, 1, 0.35298361593593297),  # 突触数: 0

    (9, 3, 0.6965841453761311),  # 突触数: 0

    (9, 6, 0.7172513383623766),  # 突触数: 0

]

for pre, post, weight in exc_connections:
    exc_synapses.connect(i=pre, j=post)
    exc_synapses.w[len(exc_synapses.w) - 1] = weight * mV

# 添加抑制性连接
inh_connections = [

    (0, 4, 0.7998790872905992),  # 突触数: 0

    (3, 7, 0.5417326658796959),  # 突触数: 0

    (4, 0, 0.33093540694209594),  # 突触数: 0

    (5, 7, 0.5825752744795091),  # 突触数: 0

    (7, 3, 0.9319643065326362),  # 突触数: 0

    (9, 0, 0.7292961198138556),  # 突触数: 0

    (9, 5, 0.6783220778749515),  # 突触数: 0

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