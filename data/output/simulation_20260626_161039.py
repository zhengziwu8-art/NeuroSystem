
from brian2 import *
defaultclock.dt = 0.1*ms
G = NeuronGroup(1, 'dv/dt = (10*mV - v) / (10*ms) : volt', method='euler')
G.v = -70*mV
M = StateMonitor(G, 'v', record=True)
run(50*ms)
print('OK: simulation ran, spikes:', sum(M.v[0] > -50*mV))
