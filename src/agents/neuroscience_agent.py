"""
[🔴 核心] NL2SQL Agent — 自然语言转 SQL 执行器
重要性: ⭐⭐⭐ (核心 Agent)
调用方: Coordinator (src/agents/coordinator.py)
调用链: Coordinator → NeuroscienceAgent → LLMClient + get_db_schema + get_sql_system_prompt
功能: 接收用户自然语言，通过 LLM 转换为 MySQL SELECT 语句，多层校验确保 SQL 安全性
"""

from typing import Dict, Any, Optional, List
import re

from .base_agent import BaseAgent
from ..llm.client import get_llm_client
from ..tools.db_schema import get_db_schema
from ..services.sql_executor import get_sql_executor
from ..utils.config import settings
from ..llm.prompts import get_sql_system_prompt
from ..retrieval.rule_store import get_rule_store
from ..utils.logger import logger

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
        """获取 LLM 客户端（SQL 生成专用，temperature=0 确保确定性输出）"""
        if self._llm_client is None:
            from ..llm.client import LLMClient
            from ..utils.config import settings
            self._llm_client = LLMClient(temperature=0.0)
        return self._llm_client

    def execute(self, task: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Agent 的主执行入口 — 支持**内部反思循环**。

        当 SQL 执行返回 0 条记录时，自动触发反思：
          1. 诊断：LLM 分析可能的原因，生成诊断 SQL
          2. 探查：执行诊断 SQL 获取实际数据分布
          3. 修正：基于诊断结果，LLM 生成修正后的 SQL
          4. 执行：执行修正后的 SQL 并返回

        参数：
            task: 用户输入的自然语言查询字符串
            context: 可选的上下文信息
        返回：
            dict: { success, sql, response, data, ... }
        """
        logger.info(f"收到 NL2SQL 任务: {task[:100]}...")
        try:
            sql = self._process_nl_to_sql(task, context)
            response_text = ""
            exec_result = None

            # 友好化无效/不支持的结果
            if sql == SQL_INVALID:
                response_text = "⚠️ 无法将您的查询转换为 SQL 语句。请尝试更明确的描述，例如「connection 表有多少条记录？」或「找出发射 GABA 的突触连接」。"
            elif sql == SQL_UNSUPPORTED:
                response_text = "⚠️ 该查询涉及当前不支持的字段或表结构。请尝试其他查询方式。"
            else:
                executor = get_sql_executor()
                exec_result = executor.execute(sql)

                if exec_result["success"] and exec_result["total"] == 0:
                    # ── 反思循环：0 条结果 → 诊断 → 修正 ──
                    logger.info("  SQL 返回 0 条，启动内部反思...")
                    corrected_sql = self._reflect_and_retry(task, sql, executor)
                    if corrected_sql and corrected_sql not in (SQL_INVALID, "0"):
                        sql = corrected_sql
                        exec_result = executor.execute(sql)

                if exec_result and exec_result["success"]:
                    formatted = executor.format_as_text(exec_result)
                    # 用 LLM 将原始结果包装成自然语言回答
                    try:
                        from ..llm.client import get_llm_client
                        nl_client = get_llm_client()
                        nl_prompt = (
                            f"用户问题：{task}\n\n"
                            f"系统从 MySQL 果蝇连接组数据库查询到以下结果：\n{formatted}\n\n"
                            f"请用自然语言回答用户，解释数据含义（如涉及数字可给出解读），"
                            f"语气专业、简洁。不要重复 SQL 语句。"
                        )
                        nl_response = nl_client.chat([
                            {"role": "system", "content": "你是一位果蝇神经科学 AI 助手，用自然语言解释数据库查询结果。"},
                            {"role": "user", "content": nl_prompt}
                        ])
                        response_text = f"{nl_response}\n\n<details><summary>查看 SQL</summary>\n\n```sql\n{sql}\n```\n</details>"
                    except Exception as nl_e:
                        logger.warning(f"LLM 自然语言包装失败，回退到原始格式: {nl_e}")
                        response_text = f"```sql\n{sql}\n```\n\n{formatted}"
                elif exec_result:
                    response_text = f"```sql\n{sql}\n```\n\n❌ 执行失败: {exec_result['error']}"

            # 保存到短期对话历史
            self._conversation_history.append({"role": "user", "content": task})
            self._conversation_history.append({"role": "assistant", "content": response_text})

            return {
                "success": True,
                "sql": sql,
                "response": response_text,
                "data": exec_result if sql not in (SQL_INVALID, SQL_UNSUPPORTED) and exec_result else None,
            }
        except Exception as e:
            logger.error(f"处理失败: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "sql": "0",
                "response": f"❌ 处理失败: {e}"
            }

    def _reflect_and_retry(self, user_input: str, original_sql: str, executor) -> Optional[str]:
        """反思循环：诊断空结果 → 生成修正 SQL。

        步骤:
          1. 让 LLM 分析空结果原因，生成诊断 SQL
          2. 执行诊断 SQL，获取实际数据分布
          3. 将诊断结果喂给 LLM，让其生成修正后的 SQL
        """
        try:
            executor = get_sql_executor()
            schema = get_db_schema()

            # ── Step 1: 诊断 ──────────────────────────────
            diag_prompt = (
                f"你是一个 SQL 诊断专家。以下查询返回了 0 条结果：\n\n"
                f"```sql\n{original_sql}\n```\n\n"
                f"数据库结构：\n{schema}\n\n"
                f"可能的原因：\n"
                f"1. 列名写错了\n"
                f"2. 表名写错了\n"
                f"3. WHERE 条件的值格式不对（如该用 LIKE 却用了 =）\n"
                f"4. 使用了错误的运算符\n"
                f"5. 数据真的不存在\n\n"
                f"请生成一条**诊断 SQL** 来验证你的假设，例如检查某个列实际有哪些值：\n"
                f"输出纯 SELECT 语句，以分号结尾，不要任何解释。"
            )
            diag_messages = [
                {"role": "system", "content": "你是一个 SQL 诊断专家。只输出纯 SQL，不要解释。"},
                {"role": "user", "content": diag_prompt},
            ]
            diag_raw = self.llm_client.chat(diag_messages).strip()
            diag_sql = self._extract_sql(diag_raw)

            if not diag_sql or not re.match(r'^\s*SELECT\b', diag_sql, re.IGNORECASE):
                logger.warning("  反思: 未能提取有效的诊断 SQL")
                return original_sql

            # ── Step 2: 探查 ──────────────────────────────
            logger.info(f"  诊断 SQL: {diag_sql[:80]}...")
            diag_result = executor.execute(diag_sql, max_rows=20)

            if not diag_result["success"]:
                logger.warning(f"  诊断 SQL 执行失败: {diag_result.get('error')}")
                return original_sql

            diag_text = executor.format_as_text(diag_result) if diag_result["rows"] else "（诊断查询也返回了空结果）"
            logger.info(f"  诊断结果: {diag_text[:200]}...")

            # ── Step 3: 修正 ──────────────────────────────
            correct_prompt = (
                f"用户原始问题：{user_input}\n\n"
                f"原 SQL 返回了 0 条结果：\n```sql\n{original_sql}\n```\n\n"
                f"你执行了诊断查询并发现：\n```\n{diag_text}\n```\n\n"
                f"数据库结构：\n{schema}\n\n"
                f"请根据诊断结果，生成一条修正后的 SELECT 语句，以分号结尾。"
            )
            correct_messages = [
                {"role": "system", "content": "你是一个 SQL 专家。根据诊断结果修正 SQL 语句。"},
                {"role": "user", "content": correct_prompt},
            ]
            correct_raw = self.llm_client.chat(correct_messages).strip()
            correct_sql = self._extract_sql(correct_raw)

            if not correct_sql or not re.match(r'^\s*SELECT\b', correct_sql, re.IGNORECASE):
                logger.warning("  反思: 未能提取有效的修正 SQL")
                return original_sql

            logger.info(f"  修正 SQL: {correct_sql[:100]}...")
            return correct_sql

        except Exception as e:
            logger.warning(f"  反思循环失败（使用原 SQL）: {e}")
            return original_sql

    def _process_nl_to_sql(self, user_input: str, context: Optional[Dict[str, Any]] = None) -> str:
        """
        核心方法：将自然语言转换为 SQL 语句
        参数：
            user_input: 用户输入的自然语言字符串
            context: 可选上下文，可包含 "history_messages" 历史对话、"mysql_table" 表偏好
        返回：
            生成的 SQL 语句字符串；若无效则返回状态码常量 SQL_INVALID
        """

        # 0. 注入 MySQL 表选择偏好
        mysql_table = (context or {}).get("mysql_table", "new")
        if mysql_table == "new":
            tables = ['connections_no_threshold', 'neurons', 'names', 'classification']
        else:
            tables = ['connection', 'neurons', 'names', 'classification']

        # 1. 获取当前数据库的表结构描述文本
        try:
            schema = get_db_schema(tables=tables)
        except Exception as e:
            logger.error(f"获取数据库 schema 失败: {e}")
            return "0"  # 若获取失败，返回字符串 "0" 表示失败

        # 2. 构建发送给大模型的系统提示词
        system_prompt = get_sql_system_prompt(user_input, mysql_table=mysql_table)

        # 2a. 注入 MySQL 表选择指令（放最后，位置更醒目）
        table_override = {
            "new": ("connections_no_threshold", "connection"),
            "old": ("connection", "connections_no_threshold"),
        }
        correct, wrong = table_override[mysql_table]
        system_prompt += (
            f"\n\n【🚨 强制表名指令 - 必须遵守】\n"
            f"当前数据库中连接表的名称为 **`{correct}`**。\n"
            f"表 `{wrong}` **不存在于当前数据库中**，使用它会返回空结果。\n"
            f"你**只能**使用 `{correct}` 表。任何对 `{wrong}` 的引用都是错误的。"
        )

        # 2b. 注入业务规则（动态规则注入，根据 mysql_table 替换表名）
        try:
            rules = get_rule_store().retrieve("nl2sql", k=8)
            if rules:
                rules_text = "\n".join(f"- {r}" for r in rules)
                if mysql_table == "new":
                    rules_text = rules_text.replace("`connection`", "`connections_no_threshold`")
                    rules_text = rules_text.replace("connection.", "connections_no_threshold.")
                    rules_text = rules_text.replace("connection`", "connections_no_threshold`")
                    rules_text = rules_text.replace(" connection ", " connections_no_threshold ")
                    rules_text = rules_text.replace("connection 表", "connections_no_threshold 表")
                system_prompt += f"\n\n【任务规则】\n{rules_text}"
        except Exception as e:
            logger.warning(f"规则检索失败（不影响主流程）: {e}")

        # 构造消息列表，符合大模型 API 规范
        messages = [
            {"role": "system", "content": system_prompt},
        ]

        # 注入 Coordinator 提供的长期记忆（跨会话语义检索）
        if context and context.get("history_messages"):
            messages.extend(context["history_messages"])

        # 注入短期对话历史（当前会话上下文）
        short_term = self._truncate_history()
        messages.extend(short_term)

        # 注入自省循环的反馈（如果有）
        if context and context.get("_retry_feedback"):
            feedback = context["_retry_feedback"]
            guidance_parts = [
                "【上次尝试的反馈】",
                feedback,
                "",
                "请分析失败原因，重新生成 SQL。注意：",
                "- 如果 SQL 返回 0 条记录，请尝试不同的查询策略",
                "  - 先用 SELECT DISTINCT `group` FROM names WHERE ... 看实际有哪些值",
                "  - 或放宽条件（如不用 AND 用 OR，或去掉一个条件）",
                "  - 或改用 LEFT JOIN / UNION",
                "- 如果用户想查表结构，请使用 SELECT ... FROM INFORMATION_SCHEMA.COLUMNS",
                "- 确保输出是纯 SELECT 语句，以分号结尾",
                "- 不要输出 -- NO_SQL 除非用户问题与数据库完全无关",
            ]
            messages.append({
                "role": "system",
                "content": "\n".join(guidance_parts),
            })

        messages.append({"role": "user", "content": user_input})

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

        # 5a. 强制表名修正：根据 mysql_table 替换表名，防 LLM 生成错误表名
        correct_table = "connections_no_threshold" if mysql_table == "new" else "connection"
        wrong_table = "connection" if mysql_table == "new" else "connections_no_threshold"
        # 替换 FROM / JOIN 后面的表名（保留大小写不敏感，替换整个词）
        sql = re.sub(
            r'\b' + re.escape(wrong_table) + r'\b',
            correct_table,
            sql,
            flags=re.IGNORECASE
        )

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

        # 使用正则匹配从 SELECT 开始到第一个分号结束的内容（支持跨行、JOIN、子查询）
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