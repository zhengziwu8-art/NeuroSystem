"""Regression tests for explicit, data-provenanced Brian2 simulation."""
from pathlib import Path

import pytest

from src.agents.flywire_agent import FlyWireAgent
from src.services.brian2_simulation_service import (
    Brian2SimulationService,
    PUBLISHED_FLYWIRE_LIF_PROFILE,
)
from src.services.code_generator import Brian2CodeGenerator
from src.services.flywire_service import SynapseConnection
from src.services.parameter_mapping import ParameterMapper
from src.services.simulation_runner import SimulationRunner


MODEL_PARAMETERS = {
    "lif": dict(PUBLISHED_FLYWIRE_LIF_PROFILE),
    "adex": {
        "tau_ms": 20, "v_rest_mv": -65, "v_threshold_mv": -50, "v_reset_mv": -58,
        "refractory_ms": 2, "delay_ms": 1.5, "weight_per_synapse": 0.5,
        "stimulus_weight": 20, "capacitance_pf": 200, "leak_conductance_ns": 10,
        "delta_t_mv": 2, "a_ns": 4, "tau_w_ms": 150, "b_pa": 80,
    },
    "izhikevich": {
        "tau_ms": 20, "v_rest_mv": -65, "v_threshold_mv": 30, "v_reset_mv": -65,
        "delay_ms": 1.5, "weight_per_synapse": 1, "stimulus_weight": 20,
        "izh_a": 0.02, "izh_b": 0.2, "izh_c": -65, "izh_d": 8, "initial_v": -65,
    },
}


def make_config(model_type: str, duration_ms: float = 20):
    return ParameterMapper().create_simple_config(
        neuron_count=3,
        connection_probability=0.5,
        duration_ms=duration_ms,
        random_seed=7,
        model_type=model_type,
        model_parameters=MODEL_PARAMETERS[model_type],
    )


def test_runner_resolves_relative_output_and_returns_unique_png(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = SimulationRunner("relative-output")
    code = """import os
from pathlib import Path
Path(os.environ['NEURO_SIMULATION_PNG']).write_bytes(b'png')
print('ok')
"""
    result = runner.run(code, filename="nested/name")
    assert result["success"] is True
    assert Path(result["filepath"]).is_absolute()
    assert Path(result["png_path"]).name == "name_result.png"


def test_runner_does_not_return_stale_png_after_failure(tmp_path):
    (tmp_path / "old.png").write_bytes(b"old")
    result = SimulationRunner(tmp_path).run("raise SystemExit(2)\n")
    assert result["success"] is False
    assert "png_path" not in result


@pytest.mark.parametrize("model_type", ["lif", "adex", "izhikevich"])
def test_all_supported_brian2_models_execute(model_type, tmp_path):
    code = Brian2CodeGenerator().generate_code(
        make_config(model_type),
        model_type=model_type,
        stimulation_rate_hz=150,
        model_parameters=MODEL_PARAMETERS[model_type],
        random_seed=7,
        chart_language="en",
    )
    result = SimulationRunner(tmp_path / model_type).run(code, filename=f"{model_type}.py")
    assert result["success"] is True, result.get("stderr")
    assert Path(result["png_path"]).is_file()
    assert "METRICS_JSON=" in result["stdout"]


def test_circuit_mapping_is_reproducible_and_excludes_unknown_nt():
    circuit = {
        "center_neuron": 10,
        "upstream": [
            {"partner_id": 2, "synapse_count": 3, "nt_type": "GABA"},
            {"partner_id": 1, "synapse_count": 5, "nt_type": "ACH"},
        ],
        "downstream": [{"partner_id": 3, "synapse_count": 2, "nt_type": None}],
    }
    kwargs = dict(
        model_type="lif", model_parameters=MODEL_PARAMETERS["lif"], duration_ms=100,
        dt_ms=0.1, parameter_source={"kind": "test"},
    )
    mapper = ParameterMapper()
    first = mapper.map_connections(circuit, 10, **kwargs).to_dict()
    second = mapper.map_connections(circuit, 10, **kwargs).to_dict()
    assert first == second
    assert len(first["connections"]) == 2
    assert len(first["runtime_data"]["excluded_connections"]) == 1


def test_agent_rejects_legacy_hidden_defaults():
    agent = FlyWireAgent()
    result = agent.execute("Brian2 simulation with defaults")
    assert result["success"] is False
    assert result["data"]["requires_explicit_simulation_parameters"] is True


def test_generator_rejects_missing_parameters():
    with pytest.raises(ValueError, match="Missing explicit model parameters"):
        Brian2CodeGenerator().generate_code(
            make_config("lif"), model_type="lif", stimulation_rate_hz=150,
            model_parameters={},
        )


def test_generator_rejects_invalid_model():
    with pytest.raises(ValueError, match="Unsupported Brian2 model"):
        Brian2CodeGenerator().generate_code(
            make_config("lif"), model_type="hodgkin-huxley", stimulation_rate_hz=150,
            model_parameters=MODEL_PARAMETERS["lif"],
        )


def test_runtime_service_uses_real_connection_fields_and_provenance(tmp_path):
    class FakeFlyWire:
        _last_live_error = None
        provenance = {"data_source": "FlyWire CAVE/fafbseg", "dataset": "public", "materialization": "latest"}
        def get_upstream_partners(self, root_id, threshold):
            return [SynapseConnection(2, 10, "ACH")]
        def get_downstream_partners(self, root_id, threshold):
            return [SynapseConnection(3, 8, "GABA")]

    class FakeCodex:
        provenance = {"data_source": "Codex", "dataset": "fafb", "snapshot": 783, "live": False}
        def get_cell_stats(self, root_ids):
            return {"success": True, "count": 1, "results": [{"root_id": 1, "length_nm": 99}]}

    service = Brian2SimulationService(FakeFlyWire(), FakeCodex(), SimulationRunner(tmp_path))
    result = service.run({
        "root_id": 1, "model_type": "lif", "parameter_source": "published_flywire",
        "duration_ms": 20, "stimulation_rate_hz": 150, "connectivity_threshold": 5,
        "partner_limit": 20, "model_parameters": {}, "dt_ms": 0.1,
    })
    assert result["success"] is True, result.get("error")
    assert result["connection_count"] == 2
    assert result["runtime_data"]["morphology_stats"]["results"][0]["length_nm"] == 99
    assert result["parameter_source"]["profile_id"] == "shiu_flywire_lif"
