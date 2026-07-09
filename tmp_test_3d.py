import sys; sys.path.insert(0,'.')
import os
import time

from src.services.visualization_3d import (
    visualize_neuron_connectivity,
    visualize_connectivity_enhanced,
    visualize_multi_neuron_connectivity,
    visualize_connectivity_webgl,
    visualize_neuron_3d_best,
)

NID = 720575940613865000
OUT = 'data/visualizations'
os.makedirs(OUT, exist_ok=True)

tests = [
    ("Iter 1: Basic Connectivity", lambda: visualize_neuron_connectivity(NID, max_partners=30)),
    ("Iter 2: Enhanced", lambda: visualize_connectivity_enhanced(NID, max_partners=50)),
    ("Iter 3: Multi-Neuron", lambda: visualize_multi_neuron_connectivity(
        [NID, 720575940603231916, 720575940603356128], max_partners=30)),
    ("Iter 4: WebGL", lambda: visualize_connectivity_webgl(NID, max_nodes=150)),
    ("Iter 5: Best Auto", lambda: visualize_neuron_3d_best(NID, mode='auto')),
]

for name, fn in tests:
    print(f'\n=== {name} ===')
    start = time.time()
    try:
        r = fn()
        elapsed = time.time() - start
        html = r.get('html_path', '')
        print(f'  Status: {r.get("status")}, Time: {elapsed:.1f}s')
        print(f'  File: {os.path.basename(html) if html else "N/A"}')
        print(f'  Neurons: {r.get("neuron_count")}, Connections: {r.get("connection_count")}')
        if r.get('status') == 'error':
            print(f'  Error: {r.get("error")}')
    except Exception as e:
        print(f'  EXCEPTION: {e}')
        import traceback; traceback.print_exc()

print('\n\n=== All Output Files ===')
for f in sorted(os.listdir(OUT)):
    fp = os.path.join(OUT, f)
    if os.path.isfile(fp):
        print(f'  {f}: {os.path.getsize(fp)/1024:.0f} KB')
