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
                "description": "Generate and run a Brian2 simulation from real FlyWire connectivity. Never omit choices: no hidden model, duration, stimulus, or electrophysiology defaults are used.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "root_id": {"type": "integer"},
                        "model_type": {
                            "type": "string",
                            "enum": ["lif", "izhikevich", "adex"],
                        },
                        "parameter_source": {
                            "type": "string",
                            "enum": ["published_flywire", "manual"],
                            "description": "published_flywire is an explicitly selected Drosophila LIF calibration; AdEx and Izhikevich require manual.",
                        },
                        "duration_ms": {"type": "number", "exclusiveMinimum": 0},
                        "stimulation_rate_hz": {"type": "number", "minimum": 0},
                        "connectivity_threshold": {"type": "integer", "minimum": 1},
                        "partner_limit": {"type": "integer", "minimum": 1, "maximum": 200},
                        "dt_ms": {"type": "number", "exclusiveMinimum": 0},
                        "model_parameters": {
                            "type": "object",
                            "additionalProperties": {"type": "number"},
                            "description": "All model parameters; required when parameter_source=manual.",
                        },
                    },
                    "required": ["root_id", "model_type", "parameter_source", "duration_ms", "stimulation_rate_hz", "connectivity_threshold", "partner_limit", "dt_ms", "model_parameters"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "cave_query",
                "description": (
                    "Preferred read-only FlyWire data tool. Use live CAVE first and the "
                    "official Codex FAFB release fallback when CAVE is unavailable. Supports "
                    "cell metadata, connectivity, annotation search/stats, neuropils, NTs, and status."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "operation": {
                            "type": "string",
                            "enum": [
                                "status", "neuron_info", "connectivity",
                                "region_candidates",
                                "search_neurons", "annotation_stats",
                                "neuropil_summary", "nt_distribution", "list_tables"
                            ],
                        },
                        "root_id": {"type": "integer"},
                        "direction": {
                            "type": "string",
                            "enum": ["upstream", "downstream", "both"],
                            "default": "both",
                        },
                        "threshold": {"type": "integer", "minimum": 1, "default": 5},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 50},
                        "source_neuropil": {"type": "string"},
                        "target_neuropil": {"type": "string"},
                        "source_region": {
                            "type": "string",
                            "description": "Source brain region when no root ID is supplied.",
                        },
                        "target_region": {
                            "type": "string",
                            "description": "Target brain region when no root ID is supplied.",
                        },
                        "nt_type": {"type": "string"},
                        "field": {
                            "type": "string",
                            "enum": [
                                "group", "nt_type", "flow", "super_class", "class",
                                "sub_class", "hemilineage", "side", "nerve", "primary_type"
                            ],
                        },
                        "value": {"type": "string"},
                        "text": {"type": "string"},
                        "filters": {
                            "type": "object",
                            "additionalProperties": {
                                "oneOf": [
                                    {"type": "string"}, {"type": "integer"},
                                    {"type": "array", "items": {"type": ["string", "integer"]}}
                                ]
                            },
                        },
                    },
                    "required": ["operation"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "visualize_neuron",
                "description": (
                    "Render real FlyWire morphology using fafbseg and Navis. Produces an "
                    "interactive Plotly HTML file for embedding in chat. PNG export is "
                    "slow and should only be enabled when the user explicitly asks for a "
                    "PNG, screenshot, static image, or export; no random demo morphology "
                    "is generated."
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
                        "lod": {"type": "integer", "minimum": 0, "maximum": 3, "default": 3},
                        "mirror": {"type": "boolean", "default": False},
                        "include_brain": {"type": "boolean", "default": False},
                        "neuropils": {"type": "array", "items": {"type": "string"}},
                        "export_png": {"type": "boolean", "default": False},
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
