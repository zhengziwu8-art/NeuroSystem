"""Opt-in end-to-end checks for the CAVE-first, official Codex fallback path."""
from __future__ import annotations

import os

import pytest

from src.agents.flywire_agent import FlyWireAgent
from src.services.codex_service import get_codex_service
from src.services.flywire_service import FlyWireService


pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.getenv("RUN_CAVE_LIVE") != "1",
        reason="set RUN_CAVE_LIVE=1 to exercise CAVE plus the official FlyWire fallback",
    ),
]

ROOT = 720575940596125868  # present in the public FAFB/Codex v783 snapshot


@pytest.fixture(scope="module")
def service() -> FlyWireService:
    return FlyWireService(materialization=783)


def test_connection_status_is_usable_without_disabling_tls(service):
    status = service.connection_status()
    assert status["success"] is True
    if not status["live_cave"]:
        assert status["fallback_available"] is True
        assert status["security"].startswith("TLS verification remains enabled")
        assert status["data_source"] == "FlyWire Codex official static release"


def test_metadata_search_and_connectivity_remain_available(service):
    info = service.get_neuron_info(ROOT)
    assert info["success"] is True
    assert info["root_id"] == ROOT
    assert service.get_downstream_partners(ROOT, threshold=5)
    assert service.get_upstream_partners(ROOT, threshold=5)

    search = get_codex_service().search_neurons(
        {"nt_type": "GABA", "super_class": "sensory"}, limit=5
    )
    assert search["count"] > 0
    assert search["returned"] == 5


def test_neuropil_annotation_and_structured_agent(service):
    annotation = service.query_annotation_stats("super_class")
    pathway = service.query_neuropil_pathway("AL", "MB")
    transmitters = service.query_neuropil_nt_distribution("AL")
    assert annotation["success"] is True
    assert pathway["success"] is True
    assert transmitters["success"] is True

    agent = FlyWireAgent()
    agent._flywire_service = service
    result = agent.execute_cave_operation(
        {"operation": "connectivity", "root_id": ROOT, "direction": "downstream", "limit": 5}
    )
    assert result["success"] is True
    assert result["data"]["downstream"]
