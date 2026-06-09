"""Agent协调器 - 多Agent协调"""
from typing import Optional, Dict, Any
from .neuroscience_agent import NeuroscienceAgent
from ..utils.logger import logger


class Coordinator:
    """Agent协调器"""

    def __init__(self):
        """初始化协调器"""
        self.neuroscience_agent = NeuroscienceAgent()
        logger.info("协调器初始化完成")

    def process_query(
        self,
        query: str,
        session_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """处理用户查询"""
        logger.info(f"处理查询: {query[:50]}")

        try:
            # 调用Agent处理
            result = self.neuroscience_agent.execute(query, context)

            result["session_id"] = session_id
            result["timestamp"] = __import__('time').time()

            return result

        except Exception as e:
            logger.error(f"查询处理失败: {e}")
            return {
                "status": "error",
                "response": f"处理失败: {str(e)}",
                "session_id": session_id
            }

    def get_agent_status(self) -> Dict[str, Any]:
        """获取Agent状态"""
        return {
            "neuroscience_agent": {
                "name": self.neuroscience_agent.name,
                "tools": self.neuroscience_agent.list_tools(),
                "status": "active"
            }
        }
