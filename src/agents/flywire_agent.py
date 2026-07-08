"""
[🟡 扩展] FlyWire Agent — 神经元查询 Agent
重要性: ⭐⭐ (扩展 Agent，调用方已注册但需实际 FlyWire 数据环境)
调用方: Coordinator (src/agents/coordinator.py)
调用链: Coordinator → FlyWireAgent → flywire_service + code_generator
功能: 处理神经元连接组查询、Neuroglancer 链接生成、仿真代码生成
"""
from typing import Dict, Any, Optional

from .base_agent import BaseAgent
from ..services.flywire_service import get_flywire_service
from ..services.code_generator import get_code_generator
from ..services.simulation_runner import get_simulation_runner
from ..utils.logger import logger


class FlyWireAgent(BaseAgent):
    """Agent for FlyWire neuron queries (connectivity, location, neuroglancer links)."""

    def __init__(self, name: str = "FlyWireAgent"):
        super().__init__(name)
        self._flywire_service = None
        self._code_generator = None

    @property
    def flywire_service(self):
        if self._flywire_service is None:
            self._flywire_service = get_flywire_service()
        return self._flywire_service

    @property
    def code_generator(self):
        if self._code_generator is None:
            self._code_generator = get_code_generator()
        return self._code_generator

    def execute(self, task: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """执行 FlyWire 神经科学查询。

        根据查询内容的关键词，路由到对应的 FlyWire 服务方法：
          - "neuroglancer"/"链接" → 生成 Neuroglancer 可视化链接
          - "下游"/"downstream" → 查询下游连接伙伴
          - "上游"/"upstream" → 查询上游连接伙伴
          - "仿真"/"模拟"/"代码" → 生成并执行 Brian2 仿真代码
          - 其他含数字 ID 的 → 查询神经元基本信息
          - 均不匹配 → 返回错误

        Args:
            task: 用户查询文本
            context: 可选上下文（当前未使用，保留接口一致性）

        Returns:
            dict: {"success": bool, "response": str, "data": dict | None}
        """
        logger.info(f"FlyWireAgent 收到任务: {task[:80]}...")
        task_lower = task.lower()

        try:
            # --- Neuroglancer link ---
            if "neuroglancer" in task_lower or "链接" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    url = self.flywire_service.get_neuroglancer_url(neuron_id)
                    return {"success": True, "response": url, "data": {"neuroglancer_url": url}}
                return {"success": False, "response": "未找到有效的神经元 ID"}

            # --- Downstream partners ---
            if "下游" in task_lower or "downstream" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    partners = self.flywire_service.get_downstream_partners(neuron_id)
                    count = len(partners)
                    return {
                        "success": True,
                        "response": f"神经元 {neuron_id} 有 {count} 个下游连接",
                        "data": {"partners": partners, "count": count}
                    }

            # --- Upstream partners ---
            if "上游" in task_lower or "upstream" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    partners = self.flywire_service.get_upstream_partners(neuron_id)
                    count = len(partners)
                    return {
                        "success": True,
                        "response": f"神经元 {neuron_id} 有 {count} 个上游连接",
                        "data": {"partners": partners, "count": count}
                    }

            # --- Generate simulation code ---
            if "仿真" in task_lower or "模拟" in task_lower or "代码" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    # 同时查询上下游，构建完整的电路数据
                    upstream = self.flywire_service.get_upstream_partners(neuron_id)
                    downstream = self.flywire_service.get_downstream_partners(neuron_id)
                    
                    upstream_dicts = [
                        {"partner_id": p.partner_id, "synapse_count": p.synapse_count, "nt_type": p.nt_type}
                        for p in upstream
                    ]
                    downstream_dicts = [
                        {"partner_id": p.partner_id, "synapse_count": p.synapse_count, "nt_type": p.nt_type}
                        for p in downstream
                    ]
                    
                    circuit_data = {
                        "center_neuron": neuron_id,
                        "neuron_count": len(upstream) + len(downstream) + 1,
                        "upstream": upstream_dicts,
                        "downstream": downstream_dicts,
                    }
                    code = self.code_generator.generate_from_circuit_data(circuit_data)
                    filepath = self.code_generator.save_code(code)
                    runner = get_simulation_runner()
                    sim_result = runner.run(code)
                    if sim_result["success"]:
                        response = f"✅ 仿真完成\n```\n{sim_result['stdout'][:1000]}\n```"
                    else:
                        response = f"⚠️ 代码已生成但仿真执行失败: {sim_result.get('error', '')}"
                    return {
                        "success": True,
                        "response": response,
                        "data": {"code": code, "filepath": filepath, "simulation": sim_result},
                    }

            # --- Fallback: general neuron info ---
            neuron_id = self._extract_id(task)
            if neuron_id:
                info = self.flywire_service.get_neuron_info(neuron_id)
                return {"success": True, "response": str(info), "data": info}

            return {"success": False, "response": "无法从查询中识别神经元 ID 或操作类型"}

        except Exception as e:
            logger.error(f"FlyWireAgent 执行失败: {e}", exc_info=True)
            return {"success": False, "error": str(e), "response": f"处理失败: {e}"}

    @staticmethod
    def _extract_id(text: str) -> Optional[int]:
        """从文本中提取 15 位以上的神经元 root ID。

        Args:
            text: 可能包含神经元 ID 的文本

        Returns:
            提取到的数字 ID，或 None（未找到）
        """
        import re
        matches = re.findall(r'(\d{15,})', text)
        if matches:
            return int(matches[0])
        return None
