"""
[🟢 工具] Pydantic 数据模型 — 请求/响应模式
重要性: ⭐ (辅助)
调用方: api.py, memory/*
功能: 定义 QueryRequest/Response、TaskType、NeuronData 等 Pydantic 模型
"""
from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field
from enum import Enum


class TaskType(str, Enum):
    """任务类型"""
    DATA_QUERY = "data_query"
    CODE_GENERATION = "code_generation"
    ANALYSIS = "analysis"
    VISUALIZATION = "visualization"
    GENERAL = "general"


class QueryRequest(BaseModel):
    """查询请求"""
    query: str = Field(..., description="用户查询")
    session_id: Optional[str] = Field(None, description="会话ID")
    context: Optional[Dict[str, Any]] = Field(None, description="附加上下文")
    source: Optional[str] = Field(None, description="强制数据源: mysql / cave / auto")
    mysql_table: Optional[str] = Field(None, description="MySQL 表选择: new / old")
    mode: Optional[str] = Field(None, description="查询模式: auto / nl2sql / cave / simulation / viz3d / analysis")


class QueryResponse(BaseModel):
    """查询响应"""
    response: str = Field(..., description="Agent 响应")
    task_type: TaskType = Field(..., description="任务类型")
    data: Optional[Any] = Field(None, description="返回数据")
    metadata: Optional[Dict[str, Any]] = Field(None, description="元数据")


class NeuronData(BaseModel):
    """神经元数据"""
    neuron_id: int = Field(..., description="神经元ID")
    location: Dict[str, float] = Field(..., description="位置坐标")
    compartments: Optional[List[Dict[str, Any]]] = Field(None, description="隔室信息")
    synapses: Optional[List[Dict[str, Any]]] = Field(None, description="突触信息")


class VisualizationMode(str, Enum):
    """FlyWire morphology representation rendered by Navis."""

    MESH = "mesh"
    SKELETON = "skeleton"
    SYNAPSES = "synapses"
    MIRROR = "mirror"
    CIRCUIT = "circuit"


class FlyWireVisualizationRequest(BaseModel):
    """Unified request for real FlyWire morphology visualization."""

    root_ids: List[int] = Field(..., min_length=1, max_length=20)
    mode: VisualizationMode = VisualizationMode.MESH
    dataset: str = "public"
    materialization: int | str = "latest"
    lod: int = Field(default=3, ge=0, le=3)
    mirror: bool = False
    include_brain: bool = False
    neuropils: List[str] = Field(default_factory=list)
    export_html: bool = True
    export_png: bool = False


class FlyWireVisualizationResponse(BaseModel):
    """Artifact paths plus provenance needed to reproduce a render."""

    status: str
    root_ids: List[int] = Field(default_factory=list)
    mode: str
    html_path: Optional[str] = None
    png_path: Optional[str] = None
    data_source: Optional[str] = None
    dataset: Optional[str] = None
    materialization: Optional[int | str] = None
    demo_mode: bool = False
    error: Optional[str] = None


class Brian2SimulationRequest(BaseModel):
    """All choices needed for a provenance-aware FlyWire/Brian2 run."""

    root_id: int
    model_type: Literal["lif", "adex", "izhikevich"]
    parameter_source: Literal["published_flywire", "manual"]
    duration_ms: float = Field(..., gt=0)
    stimulation_rate_hz: float = Field(..., ge=0)
    connectivity_threshold: int = Field(..., ge=1)
    partner_limit: int = Field(..., ge=1, le=200)
    model_parameters: Dict[str, float]
    dt_ms: float = Field(..., gt=0)
    chart_language: Literal["zh", "en"] = "zh"


class CodeGenerationRequest(BaseModel):
    """代码生成请求"""
    neuron_ids: List[int] = Field(..., description="神经元ID列表")
    simulation_type: str = Field(..., description="仿真类型: brian2, nest, etc.")
    duration: float = Field(default=1000, description="仿真时长(ms)")
    parameters: Optional[Dict[str, Any]] = Field(None, description="仿真参数")


class CodeGenerationResponse(BaseModel):
    """代码生成响应"""
    code: str = Field(..., description="生成的仿真代码")
    language: str = Field(default="python", description="编程语言")
    template_used: str = Field(..., description="使用的模板")
    metadata: Optional[Dict[str, Any]] = Field(None, description="元数据")


class SynapticParameter(BaseModel):
    """突触参数"""
    size: float = Field(..., description="突触大小")
    conductance: float = Field(..., description="电导值(uS)")
    reversal_potential: float = Field(default=-70, description="反向电位(mV)")


class MemoryEntry(BaseModel):
    """记忆条目"""
    query: str = Field(..., description="用户查询")
    response: str = Field(..., description="Agent响应")
    timestamp: float = Field(..., description="时间戳")
    context: Optional[Dict[str, Any]] = Field(None, description="上下文")


class SessionState(BaseModel):
    """会话状态"""
    session_id: str = Field(..., description="会话ID")
    user_id: Optional[str] = Field(None, description="用户ID")
    created_at: float = Field(..., description="创建时间")
    last_activity: float = Field(..., description="最后活动时间")
    messages: List[MemoryEntry] = Field(default_factory=list, description="消息历史")
