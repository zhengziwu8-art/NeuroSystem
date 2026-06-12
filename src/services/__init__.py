"""
[🟡 扩展] Services 包 — 核心业务逻辑
重要性: ⭐⭐
"""

from .flywire_service import FlyWireService, get_flywire_service
from .parameter_mapping import ParameterMapper, get_parameter_mapper
from .code_generator import Brian2CodeGenerator, get_code_generator

try:
    from .visualization_3d import Visualization3DService, get_visualization_service
except ImportError:
    Visualization3DService = None
    get_visualization_service = None

__all__ = [
    "FlyWireService",
    "get_flywire_service",
    "ParameterMapper",
    "get_parameter_mapper",
    "Brian2CodeGenerator",
    "get_code_generator",
    "Visualization3DService",
    "get_visualization_service",
]
