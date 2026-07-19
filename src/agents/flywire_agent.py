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
from ..llm.client import get_llm_client
from ..utils.logger import logger


class FlyWireAgent(BaseAgent):
    """Agent for FlyWire neuron queries (connectivity, location, neuroglancer links)."""

    def __init__(self, name: str = "FlyWireAgent"):
        super().__init__(name)
        self._flywire_service = None
        self._code_generator = None
        self._llm_client = None

    @property
    def llm_client(self):
        if self._llm_client is None:
            self._llm_client = get_llm_client()
        return self._llm_client

    def _nl_wrap(self, task: str, raw_data: str, system_hint: str = "") -> str:
        """用 LLM 将原始数据包装成自然语言回答。"""
        try:
            hint_text = f"\n{system_hint}" if system_hint else ""
            prompt = (
                f"用户问题：{task}\n\n"
                f"系统查询到以下结果：{hint_text}\n{raw_data}\n\n"
                f"请用自然语言回答用户，解释数据含义，语气专业、简洁。"
            )
            return self.llm_client.chat([
                {"role": "system", "content": "你是一位果蝇神经科学 AI 助手，用自然语言解释查询结果。"},
                {"role": "user", "content": prompt}
            ])
        except Exception as e:
            logger.warning(f"LLM 自然语言包装失败: {e}")
            return raw_data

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
            # --- CAVE 通用查询（脑区通路等）---
            cave_keywords = ["通路", "脑区", "cave", "[使用cave", "分类", "递质",
                             "sensory", "motor", "interneuron", "细胞类型",
                             "super_class", "cell_type", "乙酰胆碱", "多巴胺",
                             "gaba", "ach", "glut", "神经递质", "nt",
                             "type distribution", "类型分布"]
            if any(kw in task_lower for kw in cave_keywords):
                result = self._handle_cave_query(task)
                if result:
                    raw_resp = result.get("response", "")
                    result["response"] = self._nl_wrap(task, raw_resp, "(CAVE/FlyWire 实时查询)")
                    return result

            # --- 3D Visualization ---
            if "3d" in task_lower or "可视化" in task_lower or "形态" in task_lower or "展示" in task_lower or "connectivity" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    try:
                        # 使用迭代5的最佳方案（自动选择：enhanced → webgl → demo）
                        from ..services.visualization_3d import visualize_neuron_3d_best
                        result = visualize_neuron_3d_best(neuron_id, mode='auto')
                        if result.get("status") == "success":
                            html_path = result.get("html_path", "")
                            n_count = result.get("neuron_count", 0)
                            c_count = result.get("connection_count", 0)
                            demo = result.get("demo_mode", True)
                            mode_str = "演示模式" if demo else f"真实数据 ({n_count} 神经元, {c_count} 连接)"
                            raw = f"已生成神经元 {neuron_id} 的 3D 可视化 [{mode_str}]，HTML 文件: {html_path}"
                            return {
                                "success": True,
                                "response": self._nl_wrap(task, raw, "(3D 可视化结果)"),
                                "data": {"html_path": html_path, "neuron_id": neuron_id, "demo_mode": demo,
                                         "neuron_count": n_count, "connection_count": c_count},
                            }
                        return {"success": False, "response": f"3D 可视化失败: {result.get('error', '未知错误')}"}
                    except Exception as e:
                        logger.error(f"3D 可视化异常: {e}")
                        return {"success": False, "response": f"3D 可视化异常: {e}"}
                return {"success": False, "response": "未找到有效的神经元 ID"}

        # --- Neuroglancer link ---
            if "neuroglancer" in task_lower or "链接" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    url = self.flywire_service.get_neuroglancer_url(neuron_id)
                    raw = f"神经元 {neuron_id} 的 Neuroglancer 链接: {url}"
                    return {"success": True, "response": self._nl_wrap(task, raw), "data": {"neuroglancer_url": url}}
                return {"success": False, "response": "未找到有效的神经元 ID"}

            # --- Downstream partners ---
            if "下游" in task_lower or "downstream" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    partners = self.flywire_service.get_downstream_partners(neuron_id)
                    count = len(partners)
                    raw = f"神经元 {neuron_id} 有 {count} 个下游连接"
                    return {
                        "success": True,
                        "response": self._nl_wrap(task, raw, "(下游连接查询)"),
                        "data": {"partners": partners, "count": count}
                    }

            # --- Upstream partners ---
            if "上游" in task_lower or "upstream" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    partners = self.flywire_service.get_upstream_partners(neuron_id)
                    count = len(partners)
                    raw = f"神经元 {neuron_id} 有 {count} 个上游连接"
                    return {
                        "success": True,
                        "response": self._nl_wrap(task, raw, "(上游连接查询)"),
                        "data": {"partners": partners, "count": count}
                    }

            # --- Generate simulation code ---
            if "仿真" in task_lower or "模拟" in task_lower or "代码" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    # 从 task 中解析 model_type（默认 lif）
                    model_type = "lif"
                    task_lower_full = task.lower()
                    if "izhikevich" in task_lower_full:
                        model_type = "izhikevich"
                    elif "adex" in task_lower_full or "自适应" in task_lower_full:
                        model_type = "adex"
                    # 也支持 "模型 izhikevich" 或 "模型 adex" 格式
                    import re
                    mt_match = re.search(r'模型\s*(lif|izhikevich|adex)', task_lower_full)
                    if mt_match:
                        model_type = mt_match.group(1)
                    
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
                    from ..utils.config import settings as neuro_settings
                    logger.info(f"使用模型: {model_type} 仿真神经元 {neuron_id}")
                    code = self.code_generator.generate_from_circuit_data(
                        circuit_data, 
                        model_type=model_type,
                        chart_language=getattr(neuro_settings, 'CHART_LANGUAGE', 'zh')
                    )
                    filepath = self.code_generator.save_code(code)
                    runner = get_simulation_runner()
                    sim_result = runner.run(code)
                    if sim_result["success"]:
                        raw = f"仿真完成（模型: {model_type}）\n{sim_result['stdout'][:500]}"
                    else:
                        raw = f"代码已生成但仿真执行失败: {sim_result.get('error', '')}"
                    data = {"code": code, "filepath": filepath, "simulation": sim_result, "model_type": model_type}
                    # 如果有仿真结果图片，一并返回
                    png_path = sim_result.get("png_path", "")
                    if png_path:
                        data["png_path"] = png_path
                    return {
                        "success": True,
                        "response": self._nl_wrap(task, raw, f"(Brian2 仿真, 模型: {model_type})"),
                        "data": data,
                    }

            # --- Fallback: general neuron info ---
            neuron_id = self._extract_id(task)
            if neuron_id:
                info = self.flywire_service.get_neuron_info(neuron_id)
                return {"success": True, "response": self._nl_wrap(task, str(info), "(神经元基本信息)"), "data": info}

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

    def _handle_cave_query(self, task: str) -> Optional[Dict[str, Any]]:
        """处理 CAVE API 通用查询。

        支持的类型：
          - 跨脑区通路: "AL到MB的通路"
          - 脑区分布: "AL脑区的突触"
          - 递质分布: "AL脑区的GABA占比" / "AL递质分布"
          - 神经元分类: "有多少sensory神经元" / "神经元分类统计"
        """
        import re

        task_lower = task.lower()
        neuropil_map = {"AL": ["AL", "AL_L", "AL_R"],
                        "MB": ["MB", "MB_CA", "MB_ML", "MB_PED", "MB_VL"],
                        "LO": ["LO", "LO_L", "LO_R"],
                        "ME": ["ME", "ME_L", "ME_R"]}

        # ── 神经元分类查询 ──
        if any(kw in task_lower for kw in ["分类", "sensory", "motor", "interneuron", "cell_type", "super_class"]):
            sys_name = None
            for sys in ["super_class", "cell_type", "flow"]:
                if sys in task_lower:
                    sys_name = sys
                    break
            stats = self.flywire_service.query_annotation_stats(sys_name)
            if stats["success"]:
                parts = [f"🧠 神经元分类统计 (CAVE API)"]
                parts.append("━" * 30)
                if "by_system" in stats:
                    for sys, info in stats["by_system"].items():
                        parts.append(f"  [{sys}] {info['count']} 条标注")
                        for cat, cnt in info["top_categories"].items():
                            parts.append(f"    {cat}: {cnt}")
                elif "categories" in stats:
                    parts.append(f"  [{stats['system']}]")
                    for cat, cnt in stats["categories"].items():
                        parts.append(f"    {cat}: {cnt}")
                return {"success": True, "response": "\n".join(parts), "data": stats}
            return {"success": False, "response": f"CAVE 查询失败: {stats.get('error')}"}

        # ── 递质分布查询 ──
        if any(kw in task_lower for kw in ["递质", "gaba", "ach", "glut", "神经递质", "nt",
                                           "乙酰胆碱", "多巴胺", "neurotransmitter"]):
            region = None
            nt = None
            for r in neuropil_map:
                if r.lower() in task_lower:
                    region = r
                    break
            for nt_name in ["gaba", "ach", "glut", "oct", "ser", "dop"]:
                if nt_name in task_lower:
                    nt = nt_name
                    break
            # 识别中文神经递质名称
            if "乙酰胆碱" in task_lower:
                nt = "ach"
            if "多巴胺" in task_lower:
                nt = "dop"
            # 去 MySQL 查连接递质（通过 nl2sql 更合适），这里只做 CAVE 脑区递质
            if region:
                dist = self.flywire_service.query_neuropil_nt_distribution(region, nt)
                if dist["success"]:
                    parts = [f"🧠 {region}脑区递质分布 (CAVE API)"]
                    parts.append("━" * 30)
                    parts.append(f"  突触数: {dist['synapse_count']:,}")
                    if "nt_distribution" in dist:
                        for nt_name, info in dist["nt_distribution"].items():
                            parts.append(f"    {nt_name}: {info['pct']}% ({info['count']:,})")
                    elif "nt_percentage" in dist:
                        parts.append(f"    {dist['nt_type']}: {dist['nt_percentage']}% ({dist['synapses_with_nt']:,})")
                    return {"success": True, "response": "\n".join(parts), "data": dist}
            return None  # 回退

        # ── 脑区通路/分布查询（已有逻辑）──

        found_regions = []
        for region in neuropil_map:
            if region in task.upper():
                found_regions.append(region)

        if len(found_regions) >= 2:
            # 跨脑区通路
            source, target = found_regions[0], found_regions[1]
            logger.info(f"  CAVE 通路查询: {source} -> {target}")
            pathway = self.flywire_service.query_neuropil_pathway(source, target)
            if pathway["success"]:
                msg = (
                    f"🧠 CAVE 通路查询: {source} → {target}\n"
                    f"━━━━━━━━━━━━━━━━━━━━\n"
                    f"  源脑区突触: {pathway['source_synapses']:,}\n"
                    f"  目标脑区突触: {pathway['target_synapses']:,}\n"
                    f"  共享神经元: {pathway['shared_neurons']}\n"
                    f"  估计通路数: {pathway['pathway_count']:,}\n"
                    f"  数据源: FlyWire CAVE API (fly_synapses_neuropil_v6)"
                )
                if pathway.get('shared_neurons', 0) == 0:
                    msg += (
                        f"\n\n⚠️ CAVE 公共数据栈数据有限。"
                        f"如需完整数据，请切换到 **MySQL** 模式 + **新表(2200万)** 重试，"
                        f"本地表包含全部神经纤维网数据。"
                    )
                return {"success": True, "response": msg, "data": pathway}
            return {"success": False, "response": f"CAVE 查询失败: {pathway.get('error')}"}

        elif len(found_regions) == 1:
            # 单脑区分布
            region = found_regions[0]
            logger.info(f"  CAVE 分布查询: {region}")
            dist = self.flywire_service.query_neuropil_pathway(region)
            if dist["success"]:
                parts = [f"🧠 {region}脑区突触分布 (CAVE API)"]
                parts.append("━━━━━━━━━━━━━━━━━━━━")
                parts.append(f"  总突触数: {dist['synapse_count']:,}")
                parts.append(f"  神经元数: {dist.get('neuron_count', 'N/A')}")
                if "distribution" in dist:
                    parts.append(f"  前 10 目标脑区:")
                    for target, count in list(dist["distribution"].items())[:10]:
                        parts.append(f"    → {target}: {count:,}")
                return {
                    "success": True,
                    "response": "\n".join(parts),
                    "data": dist,
                }
            return {"success": False, "response": f"CAVE 查询失败: {dist.get('error')}"}

        return None  # 无匹配脑区，回退到其他处理
