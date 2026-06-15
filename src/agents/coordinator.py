"""
[🔴 核心] Agent 协调器 v2 — 基于意图的路由调度器
重要性: ⭐⭐⭐ (核心路由)
调用方: src/llm/api.py
调用链: api.py → Coordinator → [NeuroscienceAgent/FlyWireAgent/AnalysisAgent/ChatAgent]
功能: 根据关键词检测用户查询意图，分派到对应 Agent，fallback 到 ChatAgent
"""
from typing import Optional, Dict, Any
from pathlib import Path

from .neuroscience_agent import NeuroscienceAgent
from .flywire_agent import FlyWireAgent
from .analysis_agent import AnalysisAgent
from .chat_agent import ChatAgent
from ..utils.logger import logger


# ── 简单意图关键词路由 ─────────────────────────────────────
_INTENT_RULES = [
    (["架构", "结构", "依赖", "循环依赖", "模块", "分析项目"], "analysis"),
    (["sql", "查询", "数据", "表", "select", "connection",
      "names", "neurons", "神经递质", "脑区", "突触", "GABA",
      "递质", "计数", "数量", "统计", "记录", "神经元",
      "连接数", "脑", "递质"], "nl2sql"),
    (["flywire", "neuroglancer", "链接", "上游", "下游",
      "连接组", "仿真", "模拟"], "flywire"),
]


def _detect_intent(query: str) -> str:
    """Simple keyword-based intent detection. Returns agent name."""
    q = query.lower()
    for keywords, agent_name in _INTENT_RULES:
        if any(kw in q for kw in keywords):
            return agent_name
    return "chat"  # default fallback


class Coordinator:
    """Multi-Agent coordinator with intent routing."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = project_root or Path.cwd()
        self._agents: Dict[str, Any] = {}
        logger.info("Coordinator v2 初始化完成")

    def _get_agent(self, name: str):
        """Lazy agent factory."""
        if name not in self._agents:
            if name == "nl2sql":
                self._agents[name] = NeuroscienceAgent()
            elif name == "flywire":
                self._agents[name] = FlyWireAgent()
            elif name == "analysis":
                self._agents[name] = AnalysisAgent(project_root=self.project_root)
            else:  # chat
                self._agents[name] = ChatAgent(project_root=self.project_root)
        return self._agents[name]

    def process_query(
        self,
        query: str,
        session_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Route query to the appropriate Agent and return its result."""
        logger.info(f"Coordinator v2 路由查询: {query[:50]}...")
        intent = _detect_intent(query)
        logger.info(f"  检测到意图 → {intent}")

        try:
            agent = self._get_agent(intent)
            result = agent.execute(query, context)

            result["session_id"] = session_id
            result["agent_used"] = intent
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
        """Report the status of all registered agents."""
        status = {}
        for name, agent in self._agents.items():
            status[name] = {
                "name": agent.name,
                "tools": agent.list_tools(),
                "status": "active",
            }
        for name in ["nl2sql", "flywire", "analysis", "chat"]:
            if name not in status:
                status[name] = {"name": name, "tools": [], "status": "lazy"}
        return {"agents": status}
