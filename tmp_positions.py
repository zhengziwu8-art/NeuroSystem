"""Test: Get real neuron positions from CAVE API for 3D visualization."""
import sys; sys.path.insert(0, '.')
from src.services.flywire_service import get_flywire_service
from src.utils.config import settings
import json

svc = get_flywire_service()

# Get positions for a few neurons
test_ids = [
    720575940613865000,
    720575940603231916,
    720575940603356128,
]
for nid in test_ids:
    loc = svc.get_neuron_location(nid)
    print(f'Neuron {nid}: x={loc.x:.1f}, y={loc.y:.1f}, z={loc.z:.1f}' if loc else f'Neuron {nid}: NO LOCATION')

# Get positions for all neurons in the names table (or a sample)
print('\nTrying to get positions from CAVE nuclei_v1...')
try:
    client = svc.client
    if client:
        tbl = client.materialize.query_table("nuclei_v1", limit=200)
        print(f'Got {len(tbl)} nuclei')
        print(f'Columns: {list(tbl.columns)}')
        if len(tbl) > 0:
            row = tbl.iloc[0]
            for col in tbl.columns:
                print(f'  {col}: {row[col]}')
    else:
        print('No CAVE client available')
except Exception as e:
    print(f'Error: {e}')
