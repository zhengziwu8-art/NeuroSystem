"""Offline smoke checks for the real-data FlyWire/Navis render contract."""
from __future__ import annotations

import inspect
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.services.visualization_3d import Visualization3DService


class UnavailableFlyWire:
    dataset = "public"
    materialization = "latest"
    _flywire = None

    @property
    def provenance(self):
        return {
            "data_source": "FlyWire CAVE/fafbseg",
            "dataset": "public",
            "materialization": "latest",
            "mock_data": False,
        }

    @staticmethod
    def normalize_root_ids(value):
        return [value]

    @staticmethod
    def get_mesh_neurons(*args, **kwargs):
        raise RuntimeError("offline smoke test")


def run():
    source = inspect.getsource(__import__("src.services.visualization_3d", fromlist=["*"]))
    assert "np.random" not in source, "visualization service must not fabricate random neurons"
    assert {"mesh", "skeleton", "synapses", "mirror", "circuit"}.issubset(
        Visualization3DService.VALID_MODES
    )
    with tempfile.TemporaryDirectory() as output:
        service = Visualization3DService(output, flywire_service=UnavailableFlyWire())
        result = service.visualize(720575940630479697, mode="mesh")
    assert result["status"] == "error"
    assert result["demo_mode"] is False
    assert result["mock_data"] is False
    print("Visualization contract: real data only, explicit offline failure, no random fallback")


if __name__ == "__main__":
    run()
