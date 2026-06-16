"""
[🔴 核心] BaseAgent 抽象基类
重要性: ⭐⭐⭐ (所有 Agent 的父类)
调用方: NeuroscienceAgent, FlyWireAgent, AnalysisAgent, ChatAgent
调用链: (基类，被子类继承)
功能: 定义 Agent 抽象接口，提供工具注册与管理通用功能
"""

# 导入 Python 类型提示相关工具，用于静态类型检查，提升代码可读性
from typing import Optional, Dict, Any, List
# 从 abc 模块导入 ABC（抽象基类元类）和 abstractmethod（抽象方法装饰器）
from abc import ABC, abstractmethod
# 从项目的工具模块导入统一配置好的日志记录器，用于输出 Agent 的运行状态
from ..utils.logger import logger


# 定义基类，继承自 ABC，表明这是一个抽象基类，不能直接实例化
class BaseAgent(ABC):
    """
    所有 Agent 的抽象基类（Abstract Base Class）

    作用：
    1. 规定所有子 Agent 必须拥有的属性和方法签名。
    2. 提供工具注册与管理的通用功能，避免每个子类重复造轮子。
    3. 提供统一的短期对话历史管理与 token 预算控制。
    """

    # 默认历史 token 预算（粗略按 4 字符/token 估算）
    MAX_HISTORY_TOKENS: int = 2000

    # 构造函数，当创建子类实例（如 NeuroscienceAgent()）时自动调用
    def __init__(self, name: str):
        """
        初始化 Agent 基础属性

        Args:
            name (str): Agent 的唯一标识名称，用于日志区分和工具管理。
        """
        # 保存 Agent 的名称，例如 "NeuroscienceAgent"
        self.name = name
        # 初始化一个空字典，用于存储该 Agent 专属的工具函数。
        # 格式：{"工具名称": 函数对象}
        self.tools = {}
        # 短期对话历史列表，格式：[{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
        self._conversation_history: List[Dict[str, str]] = []

    def _truncate_history(self) -> List[Dict[str, str]]:
        """截断对话历史以保持在 token 预算内（保留最近的消息）。

        Returns:
            截断后的消息列表（按时间正序）
        """
        total = 0
        truncated: List[Dict[str, str]] = []
        for msg in reversed(self._conversation_history):
            tokens = len(msg.get("content", "")) // 4
            if total + tokens > self.MAX_HISTORY_TOKENS:
                break
            total += tokens
            truncated.insert(0, msg)
        return truncated

    # 使用 @abstractmethod 装饰器，强制所有继承 BaseAgent 的子类必须重写此方法
    @abstractmethod
    def execute(self, task: str, context: Optional[Dict[str, Any]] = None) -> Any:
        """
        执行 Agent 核心任务的抽象方法（核心入口）

        每个具体的 Agent（如对话 Agent、SQL Agent）必须根据自己的业务逻辑实现此方法。

        Args:
            task (str): 用户下达的文本任务描述。
            context (Optional[Dict[str, Any]]): 可选的上下文信息（如历史对话、用户ID）。
                                                默认为 None。

        Returns:
            Any: 执行结果，可以是字符串、字典或任意 Python 对象。
        """
        # 抽象方法没有方法体，仅定义签名。如果子类未实现，实例化时会报 TypeError。
        pass

    def register_tool(self, tool_name: str, tool_func):
        """
        向当前 Agent 注册一个自定义工具函数

        例如可以将一个计算神经元参数的函数注册进来，方便在 execute 中调用。

        Args:
            tool_name (str): 工具的唯一标识名（如 "calculate_firing_rate"）。
            tool_func (Callable): 工具对应的 Python 函数对象。
        """
        # 将工具函数存入实例的工具字典中
        self.tools[tool_name] = tool_func
        # 通过全局日志记录器打印注册信息，便于运维时追踪 Agent 加载了哪些能力
        logger.info(f"Agent {self.name} 注册工具: {tool_name}")

    def list_tools(self) -> list:
        """
        列出当前 Agent 已注册的所有工具名称

        主要用于调试或前端展示 Agent 的能力列表。

        Returns:
            list: 包含所有工具名称字符串的列表。
        """
        # dict.keys() 返回一个视图，用 list() 强制转换为列表方便外部使用
        return list(self.tools.keys())