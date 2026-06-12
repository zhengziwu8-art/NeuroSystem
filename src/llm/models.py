"""
[⚪ 遗留] LLM 数据模型（未接线，保留参考）
重要性: ⭐ (遗留代码)
调用方: 无 (仅在 src/llm/__init__.py 中导出，但未被使用)
说明: 定义了 LLMConfig、ChatRequest/Response、IntentType 等模型，未被活跃模块调用
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class LLMProvider(str, Enum):
    """LLM 提供商枚举"""
    DEEPSEEK = "deepseek"
    OPENAI = "openai"
    OLLAMA = "ollama"


class LLMConfig(BaseModel):
    """LLM 配置模型"""
    provider: LLMProvider = Field(default=LLMProvider.DEEPSEEK)
    model: str = Field(default="deepseek-chat")
    api_key: Optional[str] = Field(default=None)
    base_url: Optional[str] = Field(default=None)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=1)
    top_p: float = Field(default=1.0, ge=0.0, le=1.0)
    stream: bool = Field(default=False)


class Message(BaseModel):
    """消息模型"""
    role: str = Field(..., description="消息角色: system, user, assistant")
    content: str = Field(..., description="消息内容")


class ChatRequest(BaseModel):
    """聊天请求模型"""
    messages: List[Message] = Field(..., description="消息列表")
    model: Optional[str] = Field(default=None, description="模型名称")
    temperature: Optional[float] = Field(default=None, description="温度参数")
    max_tokens: Optional[int] = Field(default=None, description="最大token数")
    stream: bool = Field(default=False, description="是否流式输出")


class ChatResponse(BaseModel):
    """聊天响应模型"""
    content: str = Field(..., description="响应内容")
    model: str = Field(..., description="使用的模型")
    usage: Optional[Dict[str, int]] = Field(default=None, description="token使用情况")
    finish_reason: Optional[str] = Field(default=None, description="结束原因")


class IntentType(str, Enum):
    """意图类型枚举"""
    SIMULATION = "simulation"
    CONNECTIVITY_QUERY = "connectivity_query"
    VISUALIZATION_3D = "visualization_3d"
    NEURON_INFO = "neuron_info"
    GENERAL_QUESTION = "general_question"
    UNKNOWN = "unknown"


class ParsedIntent(BaseModel):
    """解析后的意图模型"""
    intent_type: IntentType = Field(..., description="意图类型")
    root_id: Optional[int] = Field(default=None, description="神经元 Root ID")
    region: Optional[str] = Field(default=None, description="脑区名称")
    action: Optional[str] = Field(default=None, description="操作类型")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="其他参数")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="置信度")
    raw_query: str = Field(default="", description="原始查询")


class SimulationRequest(BaseModel):
    """仿真请求模型"""
    root_id: int = Field(..., description="神经元 Root ID")
    region: Optional[str] = Field(default=None, description="脑区名称")
    synapse_threshold: int = Field(default=5, description="突触数量阈值")
    simulation_duration: float = Field(default=100.0, description="仿真时长 (ms)")
    include_upstream: bool = Field(default=False, description="是否包含上游连接")
    include_downstream: bool = Field(default=True, description="是否包含下游连接")


class SimulationResult(BaseModel):
    """仿真结果模型"""
    success: bool = Field(..., description="是否成功")
    code: Optional[str] = Field(default=None, description="生成的 Brian2 代码")
    file_path: Optional[str] = Field(default=None, description="保存的文件路径")
    neuroglancer_url: Optional[str] = Field(default=None, description="Neuroglancer 链接")
    neuron_count: int = Field(default=0, description="神经元数量")
    synapse_count: int = Field(default=0, description="突触连接数量")
    message: str = Field(default="", description="结果消息")
    error: Optional[str] = Field(default=None, description="错误信息")


class ConnectivityResult(BaseModel):
    """连接查询结果模型"""
    root_id: int = Field(..., description="查询的神经元 ID")
    upstream_partners: List[Dict[str, Any]] = Field(default_factory=list, description="上游连接")
    downstream_partners: List[Dict[str, Any]] = Field(default_factory=list, description="下游连接")
    total_upstream: int = Field(default=0, description="上游连接总数")
    total_downstream: int = Field(default=0, description="下游连接总数")
    neuroglancer_url: Optional[str] = Field(default=None, description="Neuroglancer 链接")


class VisualizationResult(BaseModel):
    """可视化结果模型"""
    success: bool = Field(..., description="是否成功")
    html_content: Optional[str] = Field(default=None, description="HTML 内容")
    file_path: Optional[str] = Field(default=None, description="保存的文件路径")
    neuroglancer_url: Optional[str] = Field(default=None, description="Neuroglancer 链接")
    message: str = Field(default="", description="结果消息")
    error: Optional[str] = Field(default=None, description="错误信息")