
from brian2 import *
start_scope()
tau = 10*ms
eqs = 'dv/dt = (1-v)/tau : 1'
G = NeuronGroup(2, eqs, threshold='v>0.8', reset='v=0', method='exact')
G.v = [0, 0]
S = Synapses(G, G, on_pre='v_post += 0.1')
S.connect(i=0, j=1)
M = StateMonitor(G, 'v', record=True)
run(100*ms)
print('仿真运行成功, 记录到', len(M.t), '个时间点')
