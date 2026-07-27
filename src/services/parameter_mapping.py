"""Translate explicit FlyWire-derived parameters into Brian2 configurations.

Production callers must provide every electrophysiology value.  This module
does not invent membrane constants or add random biological variation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional

from ..utils.logger import logger


class NeurotransmitterType(Enum):
    EXCITATORY = "excitatory"
    INHIBITORY = "inhibitory"
    MODULATORY = "modulatory"
    UNKNOWN = "unknown"


@dataclass
class NeuronParameters:
    neuron_id: int
    tau: float
    v_rest: float
    v_threshold: float
    v_reset: float
    neuron_type: str = "LIF"
    nt_type: Optional[str] = None
    is_input: bool = False

    def __post_init__(self) -> None:
        required = (self.tau, self.v_rest, self.v_threshold, self.v_reset)
        if any(value is None or not math.isfinite(float(value)) for value in required):
            raise ValueError("NeuronParameters requires explicit finite membrane values")


@dataclass
class MappedConnection:
    pre_id: int
    post_id: int
    weight: float
    delay: float
    synapse_count: int = 0
    nt_type: Optional[str] = None
    is_excitatory: bool = True


@dataclass
class SimulationConfig:
    neurons: List[NeuronParameters] = field(default_factory=list)
    connections: List[MappedConnection] = field(default_factory=list)
    duration_ms: float = 0.0
    dt_ms: float = 0.1
    input_neurons: List[int] = field(default_factory=list)
    output_neurons: List[int] = field(default_factory=list)
    model_type: Optional[str] = None
    model_parameters: Dict[str, float] = field(default_factory=dict)
    parameter_source: Dict[str, Any] = field(default_factory=dict)
    runtime_data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "neurons": [vars(neuron).copy() for neuron in self.neurons],
            "connections": [vars(connection).copy() for connection in self.connections],
            "duration_ms": self.duration_ms,
            "dt_ms": self.dt_ms,
            "input_neurons": self.input_neurons,
            "output_neurons": self.output_neurons,
            "model_type": self.model_type,
            "model_parameters": self.model_parameters,
            "parameter_source": self.parameter_source,
            "runtime_data": self.runtime_data,
        }


class ParameterMapper:
    """Map a real FlyWire circuit using caller-supplied scientific parameters."""

    NT_TYPE_MAPPING = {
        "ACH": NeurotransmitterType.EXCITATORY,
        "GLUT": NeurotransmitterType.EXCITATORY,
        "GLU": NeurotransmitterType.EXCITATORY,
        "HIS": NeurotransmitterType.EXCITATORY,
        "GABA": NeurotransmitterType.INHIBITORY,
        "TAUR": NeurotransmitterType.INHIBITORY,
        "SER": NeurotransmitterType.MODULATORY,
        "DOP": NeurotransmitterType.MODULATORY,
        "DA": NeurotransmitterType.MODULATORY,
        "OCT": NeurotransmitterType.MODULATORY,
        "TYR": NeurotransmitterType.MODULATORY,
    }

    def __init__(
        self,
        synapse_weight_scale: Optional[float] = None,
        default_tau: Optional[float] = None,
        default_delay: Optional[float] = None,
    ) -> None:
        # Kept only for source compatibility. Missing values are never filled.
        self.synapse_weight_scale = synapse_weight_scale
        self.default_tau = default_tau
        self.default_delay = default_delay

    def _get_nt_category(self, nt_type: Optional[str]) -> NeurotransmitterType:
        if not nt_type:
            return NeurotransmitterType.UNKNOWN
        return self.NT_TYPE_MAPPING.get(str(nt_type).upper(), NeurotransmitterType.UNKNOWN)

    def map_synapse_count_to_weight(
        self,
        synapse_count: int,
        nt_type: Optional[str] = None,
        *,
        weight_per_synapse: Optional[float] = None,
    ) -> float:
        scale = self.synapse_weight_scale if weight_per_synapse is None else weight_per_synapse
        if scale is None or not math.isfinite(float(scale)) or float(scale) <= 0:
            raise ValueError("weight_per_synapse must be explicitly provided and positive")
        category = self._get_nt_category(nt_type)
        if category in {NeurotransmitterType.UNKNOWN, NeurotransmitterType.MODULATORY}:
            raise ValueError(f"Cannot infer fast synaptic sign for neurotransmitter {nt_type!r}")
        value = int(synapse_count) * float(scale)
        return -value if category is NeurotransmitterType.INHIBITORY else value

    def map_connections(
        self,
        circuit_data: Dict[str, Any],
        center_id: int,
        *,
        model_type: str,
        model_parameters: Dict[str, float],
        duration_ms: float,
        dt_ms: float,
        parameter_source: Dict[str, Any],
        runtime_data: Optional[Dict[str, Any]] = None,
    ) -> SimulationConfig:
        required = ("tau_ms", "v_rest_mv", "v_threshold_mv", "v_reset_mv", "delay_ms", "weight_per_synapse")
        missing = [name for name in required if model_parameters.get(name) is None]
        if missing:
            raise ValueError("Missing explicit model parameters: " + ", ".join(missing))

        neuron_ids = [int(center_id)]
        input_ids: list[int] = []
        output_ids: list[int] = []
        connections: list[MappedConnection] = []
        excluded: list[dict[str, Any]] = []

        def remember(value: int) -> int:
            value = int(value)
            if value not in neuron_ids:
                neuron_ids.append(value)
            return value

        for direction, rows in (("upstream", circuit_data.get("upstream", [])), ("downstream", circuit_data.get("downstream", []))):
            for row in rows:
                partner = remember(row["partner_id"])
                if direction == "upstream":
                    pre_id, post_id = partner, int(center_id)
                    input_ids.append(partner)
                else:
                    pre_id, post_id = int(center_id), partner
                    output_ids.append(partner)
                try:
                    signed = self.map_synapse_count_to_weight(
                        row["synapse_count"], row.get("nt_type"),
                        weight_per_synapse=model_parameters["weight_per_synapse"],
                    )
                except ValueError as exc:
                    excluded.append({**row, "direction": direction, "reason": str(exc)})
                    continue
                connections.append(MappedConnection(
                    pre_id=pre_id,
                    post_id=post_id,
                    weight=abs(signed),
                    delay=float(model_parameters["delay_ms"]),
                    synapse_count=int(row["synapse_count"]),
                    nt_type=row.get("nt_type"),
                    is_excitatory=signed > 0,
                ))

        nt_by_id: dict[int, Optional[str]] = {}
        for row in circuit_data.get("upstream", []):
            nt_by_id[int(row["partner_id"])] = row.get("nt_type")
        neurons = [NeuronParameters(
            neuron_id=neuron_id,
            tau=float(model_parameters["tau_ms"]),
            v_rest=float(model_parameters["v_rest_mv"]),
            v_threshold=float(model_parameters["v_threshold_mv"]),
            v_reset=float(model_parameters["v_reset_mv"]),
            neuron_type=model_type,
            nt_type=nt_by_id.get(neuron_id),
            is_input=neuron_id in input_ids,
        ) for neuron_id in neuron_ids]

        runtime = dict(runtime_data or {})
        runtime["excluded_connections"] = excluded
        config = SimulationConfig(
            neurons=neurons,
            connections=connections,
            duration_ms=float(duration_ms),
            dt_ms=float(dt_ms),
            input_neurons=list(dict.fromkeys(input_ids)) or [int(center_id)],
            output_neurons=list(dict.fromkeys(output_ids)) or [int(center_id)],
            model_type=model_type,
            model_parameters={key: float(value) for key, value in model_parameters.items()},
            parameter_source=dict(parameter_source),
            runtime_data=runtime,
        )
        logger.info("Mapped explicit simulation: %s neurons, %s connections, %s excluded", len(neurons), len(connections), len(excluded))
        return config

    def create_simple_config(
        self,
        *,
        neuron_count: int,
        connection_probability: float,
        duration_ms: float,
        random_seed: int,
        model_type: str,
        model_parameters: Dict[str, float],
    ) -> SimulationConfig:
        """Create a deterministic test circuit; parameters remain explicit."""
        import numpy as np

        rng = np.random.default_rng(random_seed)
        rows = {"upstream": [], "downstream": []}
        for index in range(1, neuron_count):
            if rng.random() <= connection_probability:
                rows["upstream"].append({"partner_id": index, "synapse_count": int(rng.integers(1, 6)), "nt_type": "ACH"})
            else:
                rows["downstream"].append({"partner_id": index, "synapse_count": int(rng.integers(1, 6)), "nt_type": "GABA"})
        rows["center_neuron"] = 0
        return self.map_connections(
            rows, 0,
            model_type=model_type,
            model_parameters=model_parameters,
            duration_ms=duration_ms,
            dt_ms=0.1,
            parameter_source={"kind": "explicit_test_parameters"},
        )


_parameter_mapper: Optional[ParameterMapper] = None


def get_parameter_mapper() -> ParameterMapper:
    global _parameter_mapper
    if _parameter_mapper is None:
        _parameter_mapper = ParameterMapper()
    return _parameter_mapper
