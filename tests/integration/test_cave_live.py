"""Opt-in online verification of every CAVE/fafbseg feature used by NeuroSystem."""
from __future__ import annotations

import os

import pandas as pd
import pytest

from src.services.flywire_service import FlyWireService, settings as flywire_settings


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_CAVE_STRICT_LIVE") != "1",
    reason="set RUN_CAVE_STRICT_LIVE=1 to require the live FlyWire services without fallback",
)
ROOT = 720575940630479697


@pytest.fixture(scope="module")
def service():
    # Keep the live suite fast while still exercising server filters/pagination.
    flywire_settings.CAVE_PAGE_SIZE = 1000
    flywire_settings.CAVE_MAX_ROWS = 1000
    return FlyWireService()


def test_cave_tables_connectivity_location_and_annotations(service):
    assert service.available
    assert service.get_neuron_location(ROOT) is not None
    downstream = service.get_downstream_partners(ROOT, threshold=1)
    upstream = service.get_upstream_partners(ROOT, threshold=1)
    assert downstream and upstream
    assert all(item.partner_id not in {0, ROOT} for item in downstream + upstream)
    stats = service.query_annotation_stats("super_class")
    assert stats["success"] and stats["total_annotations"] > 0


def test_cave_server_filtered_neuropil_and_neurotransmitters(service):
    distribution = service.query_neuropil_pathway("AL")
    transmitters = service.query_neuropil_nt_distribution("AL")
    pathway = service.query_neuropil_pathway("AL", "MB")
    assert distribution["success"] and distribution["synapse_count"] > 0
    assert transmitters["success"] and transmitters["synapse_count"] > 0
    assert pathway["success"] and "interpretation" in pathway


def test_fafbseg_root_url_mesh_skeleton_synapses_and_mirror(service):
    validation = service.validate_root_ids(ROOT)
    assert validation["valid"] is True
    assert "ngl.flywire.ai" in service.get_neuroglancer_url([ROOT])
    mesh = service.get_mesh_neurons(ROOT, lod=3)
    skeleton = service.get_skeletons(ROOT, method="auto")
    synapses = service.get_synapses(ROOT, attach=False, transmitters=True, neuropils=True)
    mirrored = service.mirror_neurons(skeleton)
    assert mesh is not None and skeleton is not None and mirrored is not None
    assert isinstance(synapses, pd.DataFrame) and not synapses.empty
