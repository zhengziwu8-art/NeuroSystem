"""
[🟡 扩展] Services 包 — 核心业务逻辑
重要性: ⭐⭐
"""

from .parameter_mapping import ParameterMapper, get_parameter_mapper
from .code_generator import Brian2CodeGenerator, get_code_generator
from .brian2_simulation_service import Brian2SimulationService, get_brian2_simulation_service

try:
    from .flywire_service import FlyWireDataError, FlyWireService, get_flywire_service
except (ImportError, KeyboardInterrupt):
    FlyWireDataError = None
    FlyWireService = None
    get_flywire_service = None

try:
    from .visualization_3d import Visualization3DService, get_visualization_service
except ImportError:
    Visualization3DService = None
    get_visualization_service = None

__all__ = [
    "FlyWireService",
    "FlyWireDataError",
    "get_flywire_service",
    "ParameterMapper",
    "get_parameter_mapper",
    "Brian2CodeGenerator",
    "get_code_generator",
    "Brian2SimulationService",
    "get_brian2_simulation_service",
    "Visualization3DService",
    "get_visualization_service",
]
