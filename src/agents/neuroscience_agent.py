"""
[🔴 核心] NL2SQL Agent — 自然语言转 SQL 执行器
重要性: ⭐⭐⭐ (核心 Agent)
调用方: Coordinator (src/agents/coordinator.py)
调用链: Coordinator → NeuroscienceAgent → LLMClient + get_db_schema + get_sql_system_prompt
功能: 接收用户自然语言，通过 LLM 转换为 MySQL SELECT 语句，多层校验确保 SQL 安全性
"""

import logging
from typing import Dict, Any, Optional, List
import re

from .base_agent import BaseAgent
from ..llm.client import get_llm_client
from ..tools.db_schema import get_db_schema
from ..services.sql_executor import get_sql_executor
from ..utils.config import settings
from ..llm.prompts import get_sql_system_prompt

# ================= 模块级日志记录器 =================

# 获取当前模块的日志记录器
# 使用 __name__ 作为日志器名称，便于在日志中定位到本模块（例如 "src.agents.neuroscience_agent"）
logger = logging.getLogger(__name__)

# ================= 常量定义 =================

# 无效查询的状态码常量，用于向调用方传递“无法处理”的信号，而非抛出异常
SQL_INVALID = "__INVALID__"       # 表示输入无效（如空输入、非数据库问题）
SQL_UNSUPPORTED = "__UNSUPPORTED__"  # 表示查询语义不支持（当前未使用，预留，用于区分“不支持的查询类型”）


class NeuroscienceAgent(BaseAgent):
    """NL2SQL Agent — 自然语言转 SQL（精简版）"""

    def __init__(self, name: str = "NeuroscienceAgent"):
        super().__init__(name)
        self._llm_client = None

    @property
    def llm_client(self):
        """获取 LLM 客户端单例（延迟初始化）"""
        if self._llm_client is None:
            self._llm_client = get_llm_client()
        return self._llm_client

    def execute(self, task: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Agent 的主执行入口
        参数：
            task: 用户输入的自然语言查询字符串
            context: 可选的上下文信息（当前未使用）
        返回：
            包含执行状态、生成的 SQL 语句或错误信息的字典
        """
        logger.info(f"收到 NL2SQL 任务: {task[:100]}...")
        try:
            sql = self._process_nl_to_sql(task)
            # 友好化无效/不支持的结果
            if sql == SQL_INVALID:
                return {
                    "success": True,
                    "sql": sql,
                    "response": "⚠️ 无法将您的查询转换为 SQL 语句。请尝试更明确的描述，例如「connection 表有多少条记录？」或「找出发射 GABA 的突触连接」。"
                }
            if sql == SQL_UNSUPPORTED:
                return {
                    "success": True,
                    "sql": sql,
                    "response": "⚠️ 该查询涉及当前不支持的字段或表结构。请尝试其他查询方式。"
                }
            # 执行 SQL 并返回结果
            executor = get_sql_executor()
            exec_result = executor.execute(sql)
            if exec_result["success"]:
                formatted = executor.format_as_text(exec_result)
                return {
                    "success": True,
                    "sql": sql,
                    "response": f"```sql\n{sql}\n```\n\n{formatted}",
                    "data": exec_result,
                }
            else:
                return {
                    "success": True,
                    "sql": sql,
                    "response": f"```sql\n{sql}\n```\n\n❌ 执行失败: {exec_result['error']}",
                    "data": exec_result,
                }
        except Exception as e:
            logger.error(f"处理失败: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "sql": "0",
                "response": f"❌ 处理失败: {e}"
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