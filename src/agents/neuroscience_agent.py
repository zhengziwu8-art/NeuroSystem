"""
神经科学 Agent - 当前版本：自然语言转 SQL 执行器
功能：接收用户的自然语言查询，通过大模型转换为 SQL 语句并返回

设计原则：
1. 单一职责：本模块仅负责 NL2SQL 转换，不执行实际数据库操作。
2. 依赖倒置：通过工厂函数获取外部服务，而非直接实例化，降低耦合。
3. 防御性编程：对 LLM 输出进行多层校验，确保 SQL 安全性。
"""

# ================= 标准库导入 =================
import logging  # 日志记录模块，用于输出运行信息、错误等
import pymysql  # MySQL 数据库驱动，用于执行 SQL 查询（当前版本中暂未启用，保留备用）
from typing import Dict, Any, Optional, List  # 类型提示，提高代码可读性和 IDE 支持
import re  # 正则表达式模块，用于 SQL 格式验证

# ================= 项目内部模块导入 =================

# 基类导入
from .base_agent import BaseAgent  # Agent 基类，提供基础框架（如工具注册等）

# 服务层导入（均为预留扩展接口，当前版本未调用）
from ..services.flywire_service import get_flywire_service, FlyWireService  # FlyWire 连接组服务（当前未用，保留扩展）
from ..services.parameter_mapping import get_parameter_mapper, ParameterMapper  # 参数映射服务（当前未用，保留扩展）
from ..services.code_generator import get_code_generator, Brian2CodeGenerator  # Brian2 代码生成器（当前未用，保留扩展）

# 核心依赖：大模型客户端
from ..llm.client import get_llm_client  # 获取大模型客户端的工厂函数

# 工具函数：获取数据库结构
from src.tools.db_schema import get_db_schema  # 获取数据库表结构的函数，用于构造 Prompt

# 配置与提示词
from ..utils.config import settings  # 项目配置对象，包含数据库连接、API 密钥等
from src.llm.prompts import get_sql_system_prompt  # 获取 NL2SQL 系统提示词的函数

# ================= 模块级日志记录器 =================

# 获取当前模块的日志记录器
# 使用 __name__ 作为日志器名称，便于在日志中定位到本模块（例如 "src.agents.neuroscience_agent"）
logger = logging.getLogger(__name__)

# ================= 常量定义 =================

# 无效查询的状态码常量，用于向调用方传递“无法处理”的信号，而非抛出异常
SQL_INVALID = "__INVALID__"       # 表示输入无效（如空输入、非数据库问题）
SQL_UNSUPPORTED = "__UNSUPPORTED__"  # 表示查询语义不支持（当前未使用，预留，用于区分“不支持的查询类型”）


class NeuroscienceAgent(BaseAgent):
    """神经科学专用 Agent - NL2SQL 精简版"""

    def __init__(self, name: str = "NeuroscienceAgent"):
        """初始化 Agent 实例"""
        super().__init__(name)  # 调用父类 BaseAgent 的构造方法

        # 延迟初始化服务对象（仅声明类型，实际使用时才创建，节省资源）
        self._flywire_service: Optional[FlyWireService] = None      # FlyWire 服务实例
        self._parameter_mapper: Optional[ParameterMapper] = None    # 参数映射器实例
        self._code_generator: Optional[Brian2CodeGenerator] = None  # Brian2 代码生成器实例
        self._llm_client = None  # 大模型客户端实例

        # 注册工具（当前为空实现，预留扩展接口）
        self._register_tools()

    # 以下四个属性方法实现了服务的延迟初始化（懒加载）
    # 采用懒加载模式：实例化时不立即创建服务对象，仅声明为 None
    # 首次访问对应属性时才真正调用工厂函数创建，节省启动时间和内存
    @property
    def flywire_service(self) -> FlyWireService:
        """获取 FlyWire 服务单例"""
        if self._flywire_service is None:
            self._flywire_service = get_flywire_service()
        return self._flywire_service

    @property
    def parameter_mapper(self) -> ParameterMapper:
        """获取参数映射器单例"""
        if self._parameter_mapper is None:
            self._parameter_mapper = get_parameter_mapper()
        return self._parameter_mapper

    @property
    def code_generator(self) -> Brian2CodeGenerator:
        """获取代码生成器单例"""
        if self._code_generator is None:
            self._code_generator = get_code_generator()
        return self._code_generator

    @property
    def llm_client(self):
        """
        获取大模型客户端单例（延迟初始化）
        这是 NL2SQL 流程中最关键的依赖，负责与 DeepSeek API 交互。
        通过 get_llm_client() 工厂函数获取，隐藏了 API Key、端点等配置细节。
        """
        if self._llm_client is None:
            self._llm_client = get_llm_client()
        return self._llm_client

    def _register_tools(self):
        """注册 Agent 工具（当前无工具，预留方法）"""
        pass

    def execute(self, task: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Agent 的主执行入口
        参数：
            task: 用户输入的自然语言查询字符串
            context: 可选的上下文信息（当前未使用）
        返回：
            包含执行状态、生成的 SQL 语句或错误信息的字典
        """
        # 记录任务日志，截取前 100 字符避免过长
        logger.info(f"收到 NL2SQL 任务: {task[:100]}...")
        try:
            # 核心处理：将自然语言转换为 SQL 语句
            sql = self._process_nl_to_sql(task)
            # 返回成功结果
            return {
                "success": True,
                "sql": sql,
                "message": sql
            }
        except Exception as e:
            # 捕获任何未处理的异常，记录完整堆栈信息
            logger.error(f"处理失败: {e}", exc_info=True)
            # 返回失败结果
            return {
                "success": False,
                "error": str(e),
                "sql": "0",
                "message": "0"
            }

    def _process_nl_to_sql(self, user_input: str) -> str:
        """
        核心方法：将自然语言转换为 SQL 语句
        参数：
            user_input: 用户输入的自然语言字符串
        返回：
            生成的 SQL 语句字符串；若无效则返回状态码常量 SQL_INVALID
        """


        # 1. 获取当前数据库的表结构描述文本
        try:
            schema = get_db_schema()
        except Exception as e:
            logger.error(f"获取数据库 schema 失败: {e}")
            return "0"  # 若获取失败，返回字符串 "0" 表示失败

        # 2. 构建发送给大模型的系统提示词
        #    调用 prompts 模块中的函数，传入用户输入以生成完整 Prompt
        system_prompt = get_sql_system_prompt(user_input)

        # 构造消息列表，符合大模型 API 规范
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input}
        ]

        # 3. 调用大模型获取原始输出
        raw_output = self.llm_client.chat(messages).strip()
        logger.debug(f"LLM 原始输出: {raw_output}")

        # 4. 检查特殊标记：若模型返回 "-- NO_SQL"，表示无法处理
        if raw_output.upper().startswith("-- NO_SQL"):
            return SQL_INVALID  # 返回无效状态码

        # 5. 从原始输出中提取纯 SQL 语句
        sql = self._extract_sql(raw_output)
        if not sql:
            return SQL_INVALID  # 提取失败，返回无效状态码

        # 6. 二次验证：确保提取到的字符串以 SELECT 开头（大小写不敏感）
        if not re.match(r'^\s*SELECT\b', sql, re.IGNORECASE):
            return SQL_INVALID  # 不是 SELECT 查询，拒绝并返回无效状态码

        # 7. 返回最终有效的 SQL 语句
        return sql

    def _extract_sql(self, text: str) -> Optional[str]:
        """
        从大模型返回的原始文本中提取第一条 SELECT 语句
        参数：
            text: 大模型返回的原始字符串，可能包含额外说明、Markdown 标记等
        返回：
            提取出的纯 SQL 语句，若未找到则返回 None
        """
        import re

        # 移除可能存在的 Markdown 代码块标记，例如 ```sql 和 ```
        text = re.sub(r'```sql\s*|```', '', text, flags=re.IGNORECASE)

        # 使用正则匹配从 SELECT 开始到第一个分号结束的内容（支持跨行）
        match = re.search(r'(SELECT[\s\S]*?;)', text, re.IGNORECASE)
        if match:
            return match.group(1).strip()

        # 如果没有分号结尾的语句，则查找第一行以 SELECT 开头的文本
        for line in text.split('\n'):
            line = line.strip()
            if line.upper().startswith('SELECT'):
                return line

        # 未找到任何 SELECT 语句，返回 None
        return None


# 全局单例实例，用于延迟加载 NeuroscienceAgent 对象
_neuroscience_agent: Optional[NeuroscienceAgent] = None


def get_neuroscience_agent() -> NeuroscienceAgent:
    """
    获取神经科学 Agent 的全局单例实例
    保证整个应用生命周期中只创建一个 Agent 对象，避免重复初始化开销
    """
    global _neuroscience_agent
    if _neuroscience_agent is None:
        _neuroscience_agent = NeuroscienceAgent()
    return _neuroscience_agent