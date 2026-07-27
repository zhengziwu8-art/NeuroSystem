from __future__ import annotations

import sys
from types import SimpleNamespace

import pandas as pd
import pytest

from src.services.flywire_service import FlyWireDataError, FlyWireService


ROOT = 720575940630479697


class FakeMaterialize:
    def __init__(self, tables=None):
        self.tables = tables or {}
        self.calls = []

    def get_tables(self):
        return list(self.tables)

    def query_table(self, name, **kwargs):
        self.calls.append((name, kwargs))
        value = self.tables.get(name, pd.DataFrame())
        if isinstance(value, Exception):
            raise value
        result = value.copy()
        filters = kwargs.get("filter_in_dict", {})
        filters.update(kwargs.get("filter_equal_dict", {}))
        for column, accepted in filters.items():
            accepted_values = accepted if isinstance(accepted, list) else [accepted]
            if column in result:
                result = result[result[column].isin(accepted_values)]
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit")
        return result.iloc[offset : offset + limit if limit else None].reset_index(drop=True)


class FakeClient:
    def __init__(self, tables=None):
        self.materialize = FakeMaterialize(tables)


def test_connections_aggregate_and_remove_background_and_autapses():
    table = pd.DataFrame(
        {
            "id": range(8),
            "pre_pt_root_id": [ROOT] * 8,
            "post_pt_root_id": [0, ROOT, 10, 10, 10, 11, 11, 12],
            "connection_score": [1, 2, 3, 5, 4, 2, 2, 9],
            "ach": [0, 0, 0.9, 0.8, 0.7, 0.1, 0.2, 0.2],
            "gaba": [0, 0, 0.1, 0.2, 0.3, 0.9, 0.8, 0.8],
        }
    )
    service = FlyWireService(client=FakeClient({"synapses_nt_v1": table}))

    partners = service.get_downstream_partners(ROOT, threshold=2)

    assert [item.partner_id for item in partners] == [10, 11]
    assert [item.synapse_count for item in partners] == [3, 2]
    assert partners[0].nt_type == "ACH"
    assert partners[1].nt_type == "GABA"
    assert partners[0].avg_score == pytest.approx(4.0)


def test_real_data_failure_never_returns_mock():
    service = FlyWireService(
        client=FakeClient({"synapses_nt_v1": RuntimeError("network down")})
    )
    with pytest.raises(FlyWireDataError, match="network down"):
        service.get_downstream_partners(ROOT)


def test_ssl_failure_uses_official_codex_fallback_and_enters_cooldown(monkeypatch):
    service = FlyWireService(
        client=FakeClient({"synapses_nt_v1": RuntimeError("SSL CERTIFICATE_VERIFY_FAILED")})
    )
    codex = type(
        "FakeCodex",
        (),
        {
            "get_partners": lambda self, *args, **kwargs: {
                "partners": [{"partner_id": 42, "synapse_count": 7, "nt_type": "GABA"}]
            }
        },
    )()
    monkeypatch.setattr("src.services.flywire_service.get_codex_service", lambda: codex)

    partners = service.get_downstream_partners(ROOT)

    assert partners[0].partner_id == 42
    assert partners[0].synapse_count == 7
    assert service._last_live_error
    assert service._live_disabled_until > 0


def test_client_initialization_ssl_failure_is_not_lost(monkeypatch):
    def fail_client(*args, **kwargs):
        raise RuntimeError("SSL CERTIFICATE_VERIFY_FAILED during client initialization")

    monkeypatch.setattr("src.services.flywire_service.CAVEclient", fail_client)
    service = FlyWireService()

    with pytest.raises(FlyWireDataError, match="CERTIFICATE_VERIFY_FAILED"):
        service.require_client()

    assert service._last_live_error
    assert service._live_disabled_until > 0


def test_mesh_ssl_failure_uses_official_flat_snapshot(monkeypatch):
    class FakeFlyWireModule:
        def __init__(self):
            self.calls = []

        def get_mesh_neuron(self, root_ids, **kwargs):
            self.calls.append((root_ids, kwargs))
            if kwargs.get("dataset") == "public":
                raise RuntimeError("SSL CERTIFICATE_VERIFY_FAILED self-signed certificate")
            return ["official-flat-mesh"]

    flywire = FakeFlyWireModule()
    service = FlyWireService(client=FakeClient())
    service._flywire = flywire
    monkeypatch.setattr(
        "src.services.flywire_service.settings.FLYWIRE_MORPHOLOGY_FALLBACK_DATASET",
        "flat_783",
    )

    meshes = service.get_mesh_neurons(ROOT, lod=3)

    assert meshes == ["official-flat-mesh"]
    assert [call[1]["dataset"] for call in flywire.calls] == ["public", "flat_783"]
    provenance = service.visualization_provenance
    assert provenance["dataset"] == "flat_783"
    assert provenance["materialization"] == 783
    assert provenance["snapshot"] == 783
    assert provenance["live"] is False
    assert provenance["morphology_fallback"] is True
    assert provenance["segmentation_source"] == "precomputed://gs://flywire_v141_m783"


def test_mesh_non_transport_error_does_not_switch_dataset(monkeypatch):
    class FakeFlyWireModule:
        def get_mesh_neuron(self, *args, **kwargs):
            raise ValueError("root ID does not exist")

    service = FlyWireService(client=FakeClient())
    service._flywire = FakeFlyWireModule()
    monkeypatch.setattr(
        "src.services.flywire_service.settings.FLYWIRE_MORPHOLOGY_FALLBACK_DATASET",
        "flat_783",
    )

    with pytest.raises(FlyWireDataError, match="root ID does not exist"):
        service.get_mesh_neurons(ROOT)


def test_precomputed_skeletons_are_fetched_as_scalars_without_cave_check(monkeypatch):
    class FakeFlyWireModule:
        def __init__(self):
            self.calls = []

        def get_skeletons(self, root_id, **kwargs):
            assert isinstance(root_id, int)
            self.calls.append((root_id, kwargs))
            return SimpleNamespace(
                id=root_id,
                nodes=pd.DataFrame({"node_id": [1], "x": [0], "y": [0], "z": [0]}),
            )

    flywire = FakeFlyWireModule()
    service = FlyWireService(client=FakeClient())
    service._flywire = flywire
    monkeypatch.setitem(sys.modules, "navis", SimpleNamespace(NeuronList=lambda values: list(values)))

    result = service.get_skeletons([ROOT, ROOT + 1])

    assert [neuron.id for neuron in result] == [ROOT, ROOT + 1]
    assert [call[0] for call in flywire.calls] == [ROOT, ROOT + 1]
    assert all(call[1]["dataset"] == 783 for call in flywire.calls)
    assert service.visualization_provenance["skeleton_strategy"] == "precomputed_scalar"


def test_missing_precomputed_skeleton_is_generated_from_real_mesh(monkeypatch):
    first = SimpleNamespace(
        id=ROOT,
        nodes=pd.DataFrame({"node_id": [1], "x": [0], "y": [0], "z": [0]}),
    )
    generated = SimpleNamespace(
        id=ROOT + 1,
        nodes=pd.DataFrame({"node_id": [2], "x": [1], "y": [1], "z": [1]}),
    )

    class FakeFlyWireModule:
        def get_skeletons(self, root_id, **kwargs):
            if root_id == ROOT + 1:
                raise RuntimeError("404 precomputed skeleton not found")
            return first

    service = FlyWireService(client=FakeClient())
    service._flywire = FakeFlyWireModule()
    mesh_calls = []
    monkeypatch.setattr(
        service,
        "get_mesh_neurons",
        lambda root_ids, lod=None: mesh_calls.append((root_ids, lod)) or ["real-mesh"],
    )
    monkeypatch.setitem(
        sys.modules,
        "navis",
        SimpleNamespace(
            NeuronList=lambda values: list(values),
            skeletonize=lambda meshes: [generated],
        ),
    )

    result = service.get_skeletons([ROOT, ROOT + 1])

    assert [neuron.id for neuron in result] == [ROOT, ROOT + 1]
    assert mesh_calls[0][0] == [ROOT + 1]
    assert service.visualization_provenance["mesh_skeletonized_root_ids"] == [ROOT + 1]


def test_synapse_ssl_failure_uses_official_codex_coordinates(monkeypatch):
    class FakeFlyWireModule:
        @staticmethod
        def get_synapses(*args, **kwargs):
            raise RuntimeError("SSL CERTIFICATE_VERIFY_FAILED self-signed certificate")

    coordinates = pd.DataFrame(
        {
            "pre_root_id": [ROOT],
            "post_root_id": [ROOT + 1],
            "x": [1],
            "y": [2],
            "z": [3],
            "site_type": ["pre"],
        }
    )
    codex = SimpleNamespace(
        dataset="fafb",
        snapshot=783,
        get_synapse_coordinates=lambda root_ids: coordinates.copy(),
    )
    service = FlyWireService(client=FakeClient())
    service._flywire = FakeFlyWireModule()
    monkeypatch.setattr("src.services.flywire_service.get_codex_service", lambda: codex)

    result = service.get_synapses(ROOT)

    assert result.equals(coordinates)
    provenance = service.visualization_provenance
    assert provenance["synapse_dataset"] == "fafb"
    assert provenance["synapse_materialization"] == 783
    assert provenance["synapse_live"] is False
    assert provenance["synapse_fallback"] is True


def test_location_empty_is_none_not_random():
    service = FlyWireService(client=FakeClient({"nuclei_v1": pd.DataFrame()}))
    assert service.get_neuron_location(ROOT) is None


def test_root_id_normalization_rejects_invalid_values():
    assert FlyWireService.normalize_root_ids([ROOT, str(ROOT), ROOT + 1]) == [ROOT, ROOT + 1]
    with pytest.raises(FlyWireDataError):
        FlyWireService.normalize_root_ids([])
    with pytest.raises(FlyWireDataError):
        FlyWireService.normalize_root_ids([0])


def test_neuropil_queries_use_server_side_exact_filter_and_pagination(monkeypatch):
    rows = pd.DataFrame(
        {
            "neuropil": ["AL_L", "AL_R", "MB_L", "AL_L", "AL_R"],
            "pre_pt_root_id": [1, 2, 3, 4, 5],
            "ach": [1, 1, 1, 0, 0],
            "gaba": [0, 0, 0, 1, 1],
        }
    )
    client = FakeClient({"fly_synapses_neuropil_v6": rows})
    service = FlyWireService(client=client)
    monkeypatch.setattr("src.services.flywire_service.settings.CAVE_PAGE_SIZE", 2)

    result = service.query_neuropil_nt_distribution("AL")

    assert result["success"] is True
    assert result["synapse_count"] == 4
    calls = [call for call in client.materialize.calls if call[0] == "fly_synapses_neuropil_v6"]
    assert len(calls) >= 2
    assert calls[0][1]["filter_in_dict"]["neuropil"] == ["AL", "AL_L", "AL_R"]
    assert calls[1][1]["offset"] == 2


def test_pathway_labels_shared_neurons_as_candidates_not_direct_count():
    rows = pd.DataFrame(
        {
            "neuropil": ["AL_L", "AL_R", "MB_CA_L", "MB_CA_R"],
            "pre_pt_root_id": [1, 2, 2, 3],
        }
    )
    service = FlyWireService(client=FakeClient({"fly_synapses_neuropil_v6": rows}))

    result = service.query_neuropil_pathway("AL", "MB")

    assert result["success"] is True
    assert result["shared_neurons"] == 1
    assert result["shared_root_ids"] == [2]
    assert "not a direct" in result["interpretation"]
    assert "pathway_count" not in result
