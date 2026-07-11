"""
[🔴 核心] Agent 协调器 v3 — Function Calling 路由调度器
重要性: ⭐⭐⭐ (核心路由)
调用方: src/llm/api.py
调用链: api.py → Coordinator (LLM 选工具) → [对应 Agent]
功能: 通过 LLM Function Calling 检测用户意图，分派到对应 Agent
"""
from typing import Optional, Dict, Any
from pathlib import Path

from .neuroscience_agent import NeuroscienceAgent
from .flywire_agent import FlyWireAgent
from .analysis_agent import AnalysisAgent
from .chat_agent import ChatAgent
from ..llm.client import get_llm_client
from ..tools.definitions import get_tool_definitions
from ..retrieval.memory_store import MemoryStore
from ..retrieval.rule_store import get_rule_store
from ..utils.config import settings
from ..utils.logger import logger


# Agent 名称 → Agent 类的映射，用于 _run_agent
_AGENT_MAP = {
    "nl2sql": NeuroscienceAgent,
    "flywire_query": FlyWireAgent,
    "run_simulation": FlyWireAgent,
    "cave_query": FlyWireAgent,
    "visualize_neuron": FlyWireAgent,
    "analyze_architecture": AnalysisAgent,
    "chat": ChatAgent,
}

# tool 名称 → 应使用的 Agent 类
_TOOL_TO_AGENT = {
    "nl2sql": "nl2sql",
    "flywire_query": "flywire",
    "run_simulation": "flywire",
    "cave_query": "flywire",
    "visualize_neuron": "flywire",
    "analyze_architecture": "analysis",
    "chat": "chat",
}


class Coordinator:
    """Multi-Agent coordinator using LLM Function Calling for intent routing.
    
    支持**自省循环**：当 Agent 返回不满意的结果时，自动收集反馈并重试，
    最多重试 `MAX_RETRIES` 次，直到结果达标或耗尽次数。
    """

    MAX_RETRIES = settings.COORDINATOR_MAX_RETRIES  # 最大自省重试次数（包含首次尝试），可在 .env 或 UI 设置中调整

    def __init__(self, project_root: Optional[Path] = None):
        """初始化 Coordinator。

        Args:
            project_root: 项目根目录，默认当前工作目录
        """
        self.project_root = project_root or Path.cwd()
        self._agents: Dict[str, Any] = {}
        self._tools = get_tool_definitions()
        self._memory_store: Optional[MemoryStore] = None
        self._seed_rules()
        logger.info("Coordinator v3 (Function Calling) 初始化完成")

    @property
    def memory_store(self) -> MemoryStore:
        """获取全局 MemoryStore 实例（延迟初始化，使用 settings.CHROMA_PERSIST_DIR）"""
        if self._memory_store is None:
            self._memory_store = MemoryStore(
                chroma_persist_dir=settings.CHROMA_PERSIST_DIR
            )
        return self._memory_store

    @staticmethod
    def _seed_rules() -> None:
        """启动时自动将 docs/task_rules.md 中的规则导入 Chroma（仅在首次运行时执行）。"""
        try:
            rule_store = get_rule_store()
            if rule_store.count > 0:
                return  # 已有规则，跳过

            md_path = Path(__file__).parent.parent.parent / "docs" / "task_rules.md"
            if not md_path.exists():
                logger.warning("规则文件 docs/task_rules.md 不存在，跳过规则导入")
                return

            # 简易 Markdown 解析
            import re
            text = md_path.read_text(encoding="utf-8")
            sections = re.split(r'\n## ', text)
            for section in sections:
                if not section.strip():
                    continue
                lines = section.strip().split('\n')
                tool_name = lines[0].strip().lower().replace(' ', '_')
                rule_idx = 0
                for line in lines:
                    line = line.strip()
                    if line.startswith('- '):
                        rule_text = line[2:].strip()
                        rule_id = f"{tool_name}_{rule_idx:03d}"
                        rule_store.store(tool_name, rule_text, rule_id)
                        rule_idx += 1

            logger.info(f"规则自动导入完成，共 {rule_store.count} 条")
        except Exception as e:
            logger.warning(f"规则自动导入失败（不影响主流程）: {e}")

    def _get_agent(self, name: str):
        """获取或延迟初始化指定名称的 Agent 实例。

        Args:
            name: Agent 名称，可选 "nl2sql", "flywire", "analysis", "chat"

        Returns:
            BaseAgent 子类实例
        """
        if name not in self._agents:
            if name == "nl2sql":
                self._agents[name] = NeuroscienceAgent()
            elif name == "flywire":
                self._agents[name] = FlyWireAgent()
            elif name == "analysis":
                self._agents[name] = AnalysisAgent(project_root=self.project_root)
            else:
                self._agents[name] = ChatAgent(project_root=self.project_root)
        return self._agents[name]

    @staticmethod
    def _is_unsatisfactory(result: Dict[str, Any], query: str) -> Optional[str]:
        """评估 Agent 执行结果是否令人满意。

        返回:
            None — 结果满意
            str — 不满意原因描述，用作重试反馈
        """
        # 1. 显式失败
        if not result.get("success", True):
            error = result.get("error", "") or result.get("response", "")
            return f"执行失败: {error[:200]}"

        response = result.get("response", "")

        # 2. 空回复
        if not response or len(response.strip()) < 5:
            return "回复为空或过短，未能回答问题"

        # 3. 已知的 NL2SQL 兜底消息（LLM 无法生成 SQL）
        nl2sql_fallbacks = [
            "无法将您的查询转换为 SQL",
            "请尝试更明确的描述",
            "-- NO_SQL",
            "SQL_INVALID",
        ]
        for fb in nl2sql_fallbacks:
            if fb in response:
                return f"LLM 无法为此查询生成有效 SQL: {response[:150]}"

        # 4. 结果中包含了错误/异常关键词
        # 排除架构分析报告（以 # 项目架构分析报告 开头）
        if response.strip().startswith("# 项目架构分析报告"):
            return None  # 架构报告直达，不做关键词检查
        error_indicators = ["报错", "失败", "出错", "exception", "traceback"]
        if any(indicator in response.lower() for indicator in error_indicators):
            return f"回复疑似包含错误: {response[:150]}"

        # 5. SQL 查询返回空结果（共 0 条记录）
        if "共 0 条记录" in response:
            return "SQL 查询执行成功但返回 0 条记录，请尝试不同的查询策略"

        return None  # 满意

    def _run_agent_once(
        self,
        agent: Any,
        tool_name: str,
        query: str,
        context: Dict[str, Any],
        args: Dict[str, Any],
    ) -> Dict[str, Any]:
        """单次 Agent 执行，根据 tool_name 做参数增强。"""
        agent_key = _TOOL_TO_AGENT.get(tool_name, "chat")
        if tool_name == "flywire_query" and agent_key == "flywire":
            action = args.get("action", "downstream")
            nid = args.get("neuron_id", "")
            enhanced_query = f"{action} {nid}" if action and nid else query
            return agent.execute(enhanced_query, context)
        elif tool_name == "run_simulation" and agent_key == "flywire":
            nid = args.get("neuron_id", "")
            enhanced_query = f"仿真 {nid}" if nid else query
            return agent.execute(enhanced_query, context)
        elif tool_name == "visualize_neuron" and agent_key == "flywire":
            nid = args.get("neuron_id", "")
            color = args.get("color", "blue")
            enhanced_query = f"3D connectivity {nid}" if nid else query
            return agent.execute(enhanced_query, context)
        else:
            return agent.execute(query, context)

    def process_query(
        self,
        query: str,
        session_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        source: Optional[str] = None,
        mysql_table: Optional[str] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """处理用户查询：记忆加载 → LLM 意图识别 → Agent 分配 → 自省执行 → 记忆保存。

        支持**自省循环**：若 Agent 返回不满意的结果（空回复/报错/无法生成 SQL），
        自动收集反馈并重试，最多 MAX_RETRIES 次。

        Args:
            query: 用户输入的查询文本
            session_id: 可选的会话 ID，不传则自动生成
            context: 可选上下文 dict，执行过程中会注入 "history_messages" / "session_id" / "_retry_feedback"

        Returns:
            dict: { status, response, session_id, agent_used, timestamp, ... }
        """
        logger.info(f"Coordinator v3 路由查询: {query[:50]}...")

        try:
            # ── 初始化 context ──────────────────────────────────
            context = context or {}
            if mysql_table:
                context["mysql_table"] = mysql_table  # "new" / "old"
            try:
                history = self.memory_store.query(query, k=3)
                if history:
                    context["history_messages"] = [
                        {"role": "system", "content": f"[相关历史对话]\n{h}"}
                        for h in history
                    ]
                context["session_id"] = session_id
            except Exception as e:
                logger.warning(f"记忆加载失败（不影响主流程）: {e}")

            # ── 意图路由 (mode 优先于 source) ────────────────
            if source == "simulation":
                tool_name = "run_simulation"
                # 确保查询包含仿真关键词，让 FlyWireAgent 能正确路由
                if not any(kw in query for kw in ["仿真", "模拟", "代码"]):
                    query = f"仿真 {query}"
                args = {"neuron_id": 0, "query": query}
                logger.info("  [强制路由] → run_simulation (source=simulation)")
            elif source == "viz3d":
                tool_name = "visualize_neuron"
                if not any(kw in query for kw in ["3d", "可视化", "形态", "展示"]):
                    query = f"3D connectivity {query}"
                args = {"neuron_id": 0, "query": query}
                logger.info("  [强制路由] → visualize_neuron (source=viz3d)")
            elif source == "analysis":
                tool_name = "analyze_architecture"
                args = {"task": query}
                logger.info("  [强制路由] → analyze_architecture (source=analysis)")
            elif source == "cave":
                tool_name = "cave_query"
                args = {"query": query}
                logger.info("  [强制路由] → cave_query (source=cave)")
            elif source == "mysql":
                tool_name = "nl2sql"
                args = {"query": query}
                logger.info("  [强制路由] → nl2sql (source=mysql)")
            else:
                llm = get_llm_client()
                intent = llm.detect_intent(query, self._tools)
                tool_name = intent.get("name", "chat")
                args = intent.get("arguments", {})
                logger.info(f"  [LLM选择] → {tool_name}")

            agent_key = _TOOL_TO_AGENT.get(tool_name, "chat")
            agent = self._get_agent(agent_key)

            # ── 自省循环 ────────────────────────────────────────
            result: Optional[Dict[str, Any]] = None
            feedback: Optional[str] = None
            iteration = 0

            while iteration < self.MAX_RETRIES:
                iteration += 1

                # 将反馈注入 context
                if feedback:
                    context["_retry_feedback"] = feedback
                    logger.info(f"  第 {iteration}/{self.MAX_RETRIES} 次重试，反馈: {feedback[:80]}...")
                else:
                    context.pop("_retry_feedback", None)

                # 执行
                result = self._run_agent_once(agent, tool_name, query, context, args)

                # 评估
                unsatisfactory_reason = self._is_unsatisfactory(result, query)
                if unsatisfactory_reason is None:
                    logger.info(f"  第 {iteration} 次结果满意")
                    break

                logger.warning(f"  第 {iteration} 次结果不满意: {unsatisfactory_reason[:80]}...")
                feedback = unsatisfactory_reason

            # ── 保存对话记忆 ────────────────────────────────────
            if result:
                try:
                    response_text = result.get("response", "")
                    if response_text and query.strip():
                        self.memory_store.save(query, response_text)
                except Exception as e:
                    logger.warning(f"记忆保存失败（不影响主流程）: {e}")

                result["session_id"] = session_id
                result["agent_used"] = tool_name
                result["timestamp"] = __import__('time').time()
                result["status"] = result.get("status", "success" if result.get("success") else "error")
                result["retry_count"] = iteration - 1  # 重试次数（不含首次）

            return result or {"status": "error", "response": "处理失败（无结果）"}

        except Exception as e:
            logger.error(f"Coordinator 处理失败: {e}", exc_info=True)
            return {
                "status": "error",
                "response": f"处理失败: {str(e)}",
                "session_id": session_id,
                "agent_used": None,
                "timestamp": __import__('time').time(),
            }

    def get_agent_status(self) -> Dict[str, Any]:
        status = {}
        for name, agent in self._agents.items():
            status[name] = {"name": agent.name, "tools": agent.list_tools(), "status": "active"}
        for name in ["nl2sql", "flywire", "analysis", "chat"]:
            if name not in status:
                status[name] = {"name": name, "tools": [], "status": "lazy"}
        return {"agents": status}
