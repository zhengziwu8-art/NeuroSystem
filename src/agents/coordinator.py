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
    "analyze_architecture": AnalysisAgent,
    "chat": ChatAgent,
}

# tool 名称 → 应使用的 Agent 类
_TOOL_TO_AGENT = {
    "nl2sql": "nl2sql",
    "flywire_query": "flywire",
    "run_simulation": "flywire",
    "analyze_architecture": "analysis",
    "chat": "chat",
}


class Coordinator:
    """Multi-Agent coordinator using LLM Function Calling for intent routing."""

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

    def process_query(
        self,
        query: str,
        session_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """处理用户查询：记忆加载 → LLM 意图识别 → Agent 分配 → 执行 → 记忆保存。

        Args:
            query: 用户输入的查询文本
            session_id: 可选的会话 ID，不传则自动生成
            context: 可选上下文 dict，执行过程中会注入 "history_messages" 和 "session_id"

        Returns:
            dict: {
                "status": "success" | "error",
                "response": str,
                "session_id": str,
                "agent_used": str | None,
                "timestamp": float,
                "success": bool,
                "data": dict | None,
                "sql": str | None,   # NL2SQL 时存在
            }
        """
        logger.info(f"Coordinator v3 路由查询: {query[:50]}...")

        try:
            # Step 0: 加载对话记忆，注入 context
            context = context or {}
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

            # Step 1: LLM 选择工具
            llm = get_llm_client()
            intent = llm.detect_intent(query, self._tools)
            tool_name = intent.get("name", "chat")
            args = intent.get("arguments", {})
            logger.info(f"  LLM 选择工具 → {tool_name}")

            # Step 2: 映射到 Agent 并执行
            agent_key = _TOOL_TO_AGENT.get(tool_name, "chat")
            agent = self._get_agent(agent_key)

            # 为 FlyWireAgent 传递解析后的参数
            if tool_name == "flywire_query" and agent_key == "flywire":
                action = args.get("action", "downstream")
                nid = args.get("neuron_id", "")
                enhanced_query = f"{action} {nid}" if action and nid else query
                result = agent.execute(enhanced_query, context)
            elif tool_name == "run_simulation" and agent_key == "flywire":
                nid = args.get("neuron_id", "")
                enhanced_query = f"仿真 {nid}" if nid else query
                result = agent.execute(enhanced_query, context)
            else:
                result = agent.execute(query, context)

            # Step 3: 保存对话记忆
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

            return result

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
