from __future__ import annotations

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
