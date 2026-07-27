"""Data-provenanced Brian2 workflow for FlyWire circuits."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional

from .code_generator import get_code_generator
from .codex_service import get_codex_service
from .flywire_service import get_flywire_service
from .parameter_mapping import get_parameter_mapper
from .simulation_runner import get_simulation_runner


PUBLISHED_FLYWIRE_LIF_PROFILE: Dict[str, float] = {
    "tau_ms": 20.0,
    "v_rest_mv": -52.0,
    "v_threshold_mv": -45.0,
    "v_reset_mv": -52.0,
    "refractory_ms": 2.2,
    "delay_ms": 1.8,
    "weight_per_synapse": 0.275,
    "stimulus_weight": 68.75,
}

PROFILE_PROVENANCE = {
    "kind": "published_drosophila_flywire_calibration",
    "profile_id": "shiu_flywire_lif",
    "description": "Drosophila whole-brain LIF calibration; explicitly selected, never silently applied",
    "model_repository": "https://github.com/philshiu/Drosophila_brain_model",
    "paper": "https://www.nature.com/articles/s41467-026-69443-8",
}


class Brian2SimulationService:
    VALID_MODELS = {"lif", "adex", "izhikevich"}

    def __init__(self, flywire_service=None, codex_service=None, runner=None) -> None:
        self.flywire = flywire_service or get_flywire_service()
        self.codex = codex_service or get_codex_service()
        self.runner = runner or get_simulation_runner()
        self.generator = get_code_generator()

    @staticmethod
    def profile(model_type: str, parameter_source: str, manual: Dict[str, Any]) -> tuple[Dict[str, float], Dict[str, Any]]:
        model = str(model_type).lower().strip()
        source = str(parameter_source).lower().strip()
        if source == "published_flywire":
            if model != "lif":
                raise ValueError("published_flywire currently supports LIF only; AdEx/Izhikevich require manual parameters")
            return dict(PUBLISHED_FLYWIRE_LIF_PROFILE), dict(PROFILE_PROVENANCE)
        if source != "manual":
            raise ValueError("parameter_source must be published_flywire or manual")
        if not isinstance(manual, dict) or not manual:
            raise ValueError("manual model parameters are required")
        try:
            values = {key: float(value) for key, value in manual.items() if value is not None}
        except (TypeError, ValueError) as exc:
            raise ValueError("manual model parameters must be numeric") from exc
        return values, {"kind": "user_supplied_manual", "profile_id": None}

    def run(self, request: Dict[str, Any]) -> Dict[str, Any]:
        required = ("root_id", "model_type", "parameter_source", "duration_ms",
                    "stimulation_rate_hz", "connectivity_threshold", "partner_limit", "dt_ms")
        missing = [key for key in required if request.get(key) is None]
        if missing:
            raise ValueError("Missing required simulation choices: " + ", ".join(missing))
        root_id = int(request["root_id"])
        model_type = str(request["model_type"]).lower().strip()
        if model_type not in self.VALID_MODELS:
            raise ValueError("model_type must be lif, adex, or izhikevich")
        duration_ms = float(request["duration_ms"])
        stimulation_rate_hz = float(request["stimulation_rate_hz"])
        threshold = int(request["connectivity_threshold"])
        limit = int(request["partner_limit"])
        dt_ms = float(request["dt_ms"])
        if (duration_ms <= 0 or stimulation_rate_hz < 0 or threshold < 1
                or not 1 <= limit <= 200 or dt_ms <= 0 or dt_ms > duration_ms):
            raise ValueError("duration, stimulation rate, threshold, or partner limit is out of range")

        model_parameters, parameter_source = self.profile(
            model_type, request["parameter_source"], request.get("model_parameters") or {}
        )
        upstream = self.flywire.get_upstream_partners(root_id, threshold=threshold)[:limit]
        downstream = self.flywire.get_downstream_partners(root_id, threshold=threshold)[:limit]
        rows = lambda values: [
            {"partner_id": item.partner_id, "synapse_count": item.synapse_count, "nt_type": item.nt_type}
            for item in values
        ]
        circuit = {
            "center_neuron": root_id,
            "upstream": rows(upstream),
            "downstream": rows(downstream),
        }
        root_ids = [root_id] + [item.partner_id for item in upstream + downstream]
        stats = self.codex.get_cell_stats(root_ids)
        used_fallback = bool(getattr(self.flywire, "_last_live_error", None))
        connectivity_provenance = self.codex.provenance if used_fallback else {
            **self.flywire.provenance, "live": True, "snapshot": None
        }
        runtime_data = {
            "connectivity": connectivity_provenance,
            "morphology_stats": stats,
            "root_id": root_id,
            "connectivity_threshold": threshold,
            "partner_limit_per_direction": limit,
            "upstream_count": len(upstream),
            "downstream_count": len(downstream),
        }
        config = get_parameter_mapper().map_connections(
            circuit, root_id,
            model_type=model_type,
            model_parameters=model_parameters,
            duration_ms=duration_ms,
            dt_ms=dt_ms,
            parameter_source=parameter_source,
            runtime_data=runtime_data,
        )
        code = self.generator.generate_code(
            config,
            model_type=model_type,
            stimulation_rate_hz=stimulation_rate_hz,
            model_parameters=model_parameters,
            chart_language=str(request.get("chart_language") or "zh"),
        )
        result = self.runner.run(code)
        metrics: Dict[str, Any] = {}
        match = re.search(r"^METRICS_JSON=(.+)$", result.get("stdout", ""), re.MULTILINE)
        if match:
            metrics = json.loads(match.group(1))
        return {
            "success": bool(result.get("success")),
            "code": code,
            "filepath": result.get("filepath"),
            "png_path": result.get("png_path"),
            "simulation": result,
            "metrics": metrics,
            "model_type": model_type,
            "duration_ms": duration_ms,
            "stimulation_rate_hz": stimulation_rate_hz,
            "model_parameters": model_parameters,
            "parameter_source": parameter_source,
            "runtime_data": config.runtime_data,
            "neuron_count": len(config.neurons),
            "connection_count": len(config.connections),
            "data_source": connectivity_provenance.get("data_source"),
            "dataset": connectivity_provenance.get("dataset"),
            "materialization": connectivity_provenance.get("materialization"),
            "snapshot": connectivity_provenance.get("snapshot"),
            "live": connectivity_provenance.get("live", False),
            "flywire_based": True,
            **({"error": result.get("error")} if not result.get("success") else {}),
        }


_service: Optional[Brian2SimulationService] = None


def get_brian2_simulation_service() -> Brian2SimulationService:
    global _service
    if _service is None:
        _service = Brian2SimulationService()
    return _service
