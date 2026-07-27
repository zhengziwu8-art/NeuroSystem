from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.services.codex_service import CodexService


def _write_resources(root: Path) -> dict[str, Path]:
    resources = {
        "neurons": pd.DataFrame([
            {"root_id": 100, "group": "AL", "nt_type": "ACH", "nt_type_score": 0.9},
            {"root_id": 200, "group": "MB", "nt_type": "GABA", "nt_type_score": 0.8},
        ]),
        "classification": pd.DataFrame([
            {"root_id": 100, "flow": "intrinsic", "super_class": "sensory", "class": "olfactory"},
            {"root_id": 200, "flow": "intrinsic", "super_class": "central", "class": "memory"},
        ]),
        "cell_types": pd.DataFrame([
            {"root_id": 100, "primary_type": "ORN", "additional_type(s)": None},
            {"root_id": 200, "primary_type": "KC", "additional_type(s)": None},
        ]),
        "coordinates": pd.DataFrame([
            {"root_id": 100, "position": "12, 34, 56", "supervoxel_id": 999}
        ]),
        "connections": pd.DataFrame([
            {"pre_root_id": 100, "post_root_id": 200, "neuropil": "AL_R", "syn_count": 7, "nt_type": "ACH"},
            {"pre_root_id": 100, "post_root_id": 200, "neuropil": "MB_CA_R", "syn_count": 4, "nt_type": "ACH"},
            {"pre_root_id": 200, "post_root_id": 100, "neuropil": "AL_R", "syn_count": 6, "nt_type": "GABA"},
        ]),
    }
    paths = {}
    for name, frame in resources.items():
        path = root / f"{name}.csv.gz"
        frame.to_csv(path, index=False, compression="gzip")
        paths[name] = path
    return paths


def _service(tmp_path, monkeypatch):
    paths = _write_resources(tmp_path)
    service = CodexService(cache_dir=tmp_path)
    monkeypatch.setattr(service, "_resource_path", lambda resource: paths[resource])
    return service


def test_codex_metadata_search_and_location(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    info = service.get_neuron_info(100)
    search = service.search_neurons({"super_class": "sensory"})
    location = service.get_neuron_location(100)
    assert info["success"] is True
    assert info["attributes"]["primary_type"] == "ORN"
    assert info["data_source"] == "FlyWire Codex official static release"
    assert search["count"] == 1
    assert search["results"][0]["root_id"] == 100
    assert location == {
        "root_id": 100, "x": 12.0, "y": 34.0, "z": 56.0,
        "supervoxel_id": 999, **service.provenance,
    }


def test_codex_connectivity_and_neuropil_summary(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    downstream = service.get_partners(100, direction="downstream", threshold=5, limit=10)
    summary = service.neuropil_summary("AL", nt_type="ACH")
    assert downstream["count"] == 1
    assert downstream["partners"][0]["partner_id"] == 200
    assert downstream["partners"][0]["synapse_count"] == 11
    assert summary["connection_rows"] == 1
    assert summary["synapse_count"] == 7
    assert summary["nt_distribution"] == {"ACH": 7}


def test_codex_synapse_coordinates_are_chunk_filtered_and_classified(tmp_path, monkeypatch):
    path = tmp_path / "synapse_coordinates.csv.gz"
    synapses = pd.DataFrame(
        [
            {"pre_root_id": 100, "post_root_id": 200, "x": 1, "y": 2, "z": 3},
            {"pre_root_id": 300, "post_root_id": 100, "x": 4, "y": 5, "z": 6},
            {"pre_root_id": 400, "post_root_id": 500, "x": 7, "y": 8, "z": 9},
            {"pre_root_id": None, "post_root_id": 600, "x": 10, "y": 11, "z": 12},
        ]
    )
    synapses[["pre_root_id", "post_root_id"]] = synapses[
        ["pre_root_id", "post_root_id"]
    ].astype("Int64")
    synapses.to_csv(path, index=False, compression="gzip")
    service = CodexService(cache_dir=tmp_path)
    monkeypatch.setattr(service, "_resource_path", lambda resource: path)

    result = service.get_synapse_coordinates([100])

    assert len(result) == 2
    assert result["site_type"].tolist() == ["pre", "post"]
    assert result.attrs["resource"] == "synapse_coordinates"
    assert result.attrs["source_format"] == "official Codex v783 synapse coordinate release"
