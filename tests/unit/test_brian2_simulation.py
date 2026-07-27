"""Regression tests for Brian2 code generation and isolated execution."""

from pathlib import Path

import pytest

from src.agents.flywire_agent import FlyWireAgent
from src.services.code_generator import Brian2CodeGenerator
from src.services.parameter_mapping import ParameterMapper
from src.services.simulation_runner import SimulationRunner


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
    assert Path(result["filepath"]).name == "name.py"
    assert Path(result["png_path"]).is_absolute()
    assert Path(result["png_path"]).name == "name_result.png"
    assert result["stdout"].strip() == "ok"


def test_runner_does_not_return_stale_png_after_failure(tmp_path):
    (tmp_path / "old.png").write_bytes(b"old")
    result = SimulationRunner(tmp_path).run("raise SystemExit(2)\n")
    assert result["success"] is False
    assert result["returncode"] == 2
    assert "png_path" not in result


@pytest.mark.parametrize("model_type", ["lif", "adex", "izhikevich"])
def test_all_supported_brian2_models_execute(model_type, tmp_path):
    config = ParameterMapper().create_simple_config(
        neuron_count=3,
        connection_probability=0.5,
        duration_ms=5,
        random_seed=7,
    )
    code = Brian2CodeGenerator().generate_code(
        config,
        input_current=200,
        model_type=model_type,
        random_seed=7,
        chart_language="en",
    )
    result = SimulationRunner(tmp_path / model_type).run(code, filename=f"{model_type}.py")
    assert result["success"] is True, result.get("stderr")
    assert Path(result["png_path"]).is_file()
    assert "Result image:" in result["stdout"]


def test_circuit_mapping_is_reproducible():
    circuit = {
        "center_neuron": 720575940630479697,
        "upstream": [
            {"partner_id": 2, "synapse_count": 3, "nt_type": "GABA"},
            {"partner_id": 1, "synapse_count": 5, "nt_type": "ACH"},
        ],
        "downstream": [{"partner_id": 3, "synapse_count": 2, "nt_type": "GLUT"}],
    }
    mapper = ParameterMapper()
    first = mapper.map_connections(circuit, circuit["center_neuron"]).to_dict()
    second = mapper.map_connections(circuit, circuit["center_neuron"]).to_dict()
    assert first == second
    assert [neuron["neuron_id"] for neuron in first["neurons"]] == [
        circuit["center_neuron"], 2, 1, 3
    ]


def test_agent_local_demo_propagates_runner_failure(monkeypatch):
    agent = FlyWireAgent()
    agent._nl_wrap = lambda _task, raw, _hint="": raw

    class FakeGenerator:
        def generate_code(self, *_args, **_kwargs):
            return "print('generated')"

    class FakeRunner:
        def run(self, code):
            assert code == "print('generated')"
            return {
                "success": False,
                "error": "boom",
                "stderr": "trace",
                "filepath": "simulation.py",
            }

    agent._code_generator = FakeGenerator()
    monkeypatch.setattr("src.agents.flywire_agent.get_simulation_runner", lambda: FakeRunner())
    result = agent.execute("Brian2 仿真 4个神经元 模型 lif 5ms 输入电流 200pA")
    assert result["success"] is False
    assert result["error"] == "boom"
    assert result["data"]["flywire_based"] is False
    assert result["data"]["neuron_count"] == 4


def test_generator_rejects_invalid_model():
    config = ParameterMapper().create_simple_config(neuron_count=1)
    with pytest.raises(ValueError, match="不支持"):
        Brian2CodeGenerator().generate_code(config, model_type="hodgkin-huxley")
