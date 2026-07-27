from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.services.visualization_3d import Visualization3DService


ROOT = 720575940630479697


class FakeFlyWire:
    dataset = "public"
    materialization = "latest"
    _flywire = None

    @property
    def provenance(self):
        return {
            "data_source": "FlyWire CAVE/fafbseg",
            "dataset": self.dataset,
            "datastack": "flywire_fafb_public",
            "materialization": self.materialization,
            "mock_data": False,
        }

    @staticmethod
    def normalize_root_ids(values):
        return [values] if isinstance(values, int) else list(values)

    @staticmethod
    def get_mesh_neurons(root_ids, lod=None):
        return [f"mesh:{root_id}:{lod}" for root_id in root_ids]

    @staticmethod
    def get_skeletons(root_ids):
        return [f"skeleton:{root_id}" for root_id in root_ids]

    @staticmethod
    def get_synapses(root_ids, **kwargs):
        return pd.DataFrame({"pre_x": [1, 2], "pre_y": [3, 4], "pre_z": [5, 6]})

    @staticmethod
    def mirror_neurons(neurons):
        return [f"mirror:{neuron}" for neuron in neurons]

    @staticmethod
    def get_neuropil_volumes(neuropils):
        return [f"volume:{name}" for name in neuropils]


def _service(tmp_path, monkeypatch):
    service = Visualization3DService(tmp_path, flywire_service=FakeFlyWire())

    def write_html(objects, colors, synapses, title, output):
        Path(output).write_text("<html>real</html>", encoding="utf-8")

    def write_png(objects, colors, synapses, title, output):
        Path(output).write_bytes(b"png")

    monkeypatch.setattr(service, "_plot_interactive", write_html)
    monkeypatch.setattr(service, "_plot_static", write_png)
    monkeypatch.setattr(service, "_brain_template", lambda: "brain")
    return service


def test_mesh_render_reports_real_provenance_and_writes_both_artifacts(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    objects, colors, _, _ = service._prepare_scene(
        [ROOT], "mesh", lod=1, mirror=False, include_brain=True, neuropils=None
    )
    result = service.visualize(
        ROOT, mode="mesh", lod=1, include_brain=True
    )

    assert result["status"] == "success"
    assert result["representation"] == "mesh"
    assert result["brain_template"] is True
    assert result["demo_mode"] is False
    assert result["mock_data"] is False
    assert objects == [f"mesh:{ROOT}:1", "brain"]
    assert colors == [service.PALETTE[0], "#e6e6e6"]
    assert Path(result["html_path"]).is_file()
    assert Path(result["png_path"]).is_file()


def test_visualization_reports_actual_morphology_fallback_provenance(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    service.flywire.visualization_provenance = {
        **service.flywire.provenance,
        "data_source": "FlyWire official public flat snapshot via fafbseg",
        "dataset": "flat_783",
        "materialization": 783,
        "snapshot": 783,
        "live": False,
        "morphology_fallback": True,
    }

    result = service.visualize(ROOT, mode="mesh", export_png=False)

    assert result["status"] == "success"
    assert result["dataset"] == "flat_783"
    assert result["snapshot"] == 783
    assert result["live"] is False
    assert result["morphology_fallback"] is True


def test_synapse_render_uses_real_synapse_table(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    _, colors, _, _ = service._prepare_scene(
        [ROOT], "synapses", lod=None, mirror=False, include_brain=False, neuropils=None
    )
    result = service.visualize(ROOT, mode="synapses")
    assert result["status"] == "success"
    assert result["synapse_count"] == 2
    assert result["representation"] == "skeleton"
    assert colors == ["#777777"]


def test_codex_site_types_render_as_distinct_pre_and_post_sets():
    table = pd.DataFrame(
        {
            "x": [1, 4, 7],
            "y": [2, 5, 8],
            "z": [3, 6, 9],
            "site_type": ["pre", "post", "pre_post"],
        }
    )

    sets = Visualization3DService._synapse_coordinate_sets(table)

    assert [label for _, label, _ in sets] == [
        "presynaptic sites",
        "postsynaptic sites",
        "internal synapses",
    ]
    assert [color for _, _, color in sets] == ["#e31a1c", "#00bcd4", "#984ea3"]


def test_mirror_overlay_marks_result_and_doubles_scene_morphologies(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    objects, colors, _, metadata = service._prepare_scene(
        [ROOT], "mirror", lod=2, mirror=False, include_brain=False, neuropils=None
    )
    assert metadata["mirrored"] is True
    assert len(objects) == 2
    assert colors == ["#111111", "#e31a1c"]


def test_fetch_error_is_explicit_and_never_creates_demo(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    service.flywire.get_mesh_neurons = lambda *args, **kwargs: (_ for _ in ()).throw(
        RuntimeError("CAVE unavailable")
    )
    result = service.visualize(ROOT, mode="mesh")
    assert result["status"] == "error"
    assert "CAVE unavailable" in result["error"]
    assert result["demo_mode"] is False
    assert not list(tmp_path.glob("*.html"))


def test_unsupported_mode_fails_before_remote_access(tmp_path, monkeypatch):
    result = _service(tmp_path, monkeypatch).visualize(ROOT, mode="random-demo")
    assert result == {"status": "error", "error": "Unsupported visualization mode: random-demo"}
