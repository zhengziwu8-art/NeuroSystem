"""OpenAI-compatible function definitions used by the coordinator."""
from typing import Any


def get_tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "nl2sql",
                "description": "Query the configured local FlyWire MySQL mirror with natural language.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "flywire_query",
                "description": "Query real-time FlyWire CAVE connectivity, location, metadata, or a Neuroglancer link.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["downstream", "upstream", "neuroglancer", "info"],
                        },
                        "neuron_id": {"type": "integer"},
                    },
                    "required": ["action", "neuron_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "run_simulation",
                "description": "Generate and run a Brian2 simulation from a FlyWire neuron or a local demonstration circuit.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "neuron_id": {"type": "integer"},
                        "neuron_count": {"type": "integer", "minimum": 1, "maximum": 500, "default": 10},
                        "model_type": {
                            "type": "string",
                            "enum": ["lif", "izhikevich", "adex"],
                            "default": "lif",
                        },
                        "duration_ms": {"type": "number", "exclusiveMinimum": 0, "default": 100.0},
                        "input_current": {"type": "number", "default": 20.0},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "cave_query",
                "description": "Run server-filtered CAVE neuropil, annotation, or neurotransmitter queries against real FlyWire data.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "visualize_neuron",
                "description": (
                    "Render real FlyWire morphology using fafbseg and Navis. Produces an "
                    "interactive Plotly HTML file and an optional publication-style PNG; "
                    "no random demo morphology is generated."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "neuron_id": {"type": "integer"},
                        "root_ids": {
                            "type": "array",
                            "items": {"type": "integer"},
                            "maxItems": 20,
                        },
                        "mode": {
                            "type": "string",
                            "enum": ["mesh", "skeleton", "synapses", "mirror", "circuit"],
                            "default": "mesh",
                        },
                        "dataset": {"type": "string", "default": "public"},
                        "materialization": {
                            "description": "CAVE materialization version or latest",
                            "oneOf": [{"type": "integer"}, {"type": "string"}],
                            "default": "latest",
                        },
                        "lod": {"type": "integer", "minimum": 0, "maximum": 3, "default": 2},
                        "mirror": {"type": "boolean", "default": False},
                        "include_brain": {"type": "boolean", "default": False},
                        "neuropils": {"type": "array", "items": {"type": "string"}},
                        "export_png": {"type": "boolean", "default": True},
                    },
                    "required": ["neuron_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "chat",
                "description": "Answer a general neuroscience question without accessing project data.",
                "parameters": {
                    "type": "object",
                    "properties": {"message": {"type": "string"}},
                    "required": ["message"],
                },
            },
        },
    ]
