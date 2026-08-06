"""
[🟡 扩展] FlyWire Agent — 神经元查询 Agent
重要性: ⭐⭐ (扩展 Agent，调用方已注册但需实际 FlyWire 数据环境)
调用方: Coordinator (src/agents/coordinator.py)
调用链: Coordinator → FlyWireAgent → flywire_service + code_generator
功能: 处理神经元连接组查询、Neuroglancer 链接生成、仿真代码生成
"""
from typing import Dict, Any, Optional
import re

from .base_agent import BaseAgent
from ..services.flywire_service import get_flywire_service
from ..services.code_generator import get_code_generator
from ..services.simulation_runner import get_simulation_runner
from ..services.parameter_mapping import get_parameter_mapper
from ..services.codex_service import get_codex_service
from ..services.brian2_simulation_service import get_brian2_simulation_service
from ..llm.client import get_llm_client
from ..utils.config import settings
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
            structured_simulation = (context or {}).get("simulation")
            if structured_simulation:
                data = get_brian2_simulation_service().run(structured_simulation)
                metrics = data.get("metrics") or {}
                if data.get("success"):
                    raw = (
                        f"Brian2 simulation complete: model={data['model_type']}, "
                        f"neurons={data['neuron_count']}, spikes={metrics.get('spike_count', 'n/a')}, "
                        f"mean_rate={metrics.get('mean_rate_hz', 'n/a')} Hz."
                    )
                else:
                    raw = f"Brian2 simulation failed: {data.get('error', 'unknown error')}"
                return {
                    "success": bool(data.get("success")),
                    "response": self._nl_wrap(task, raw, "(Brian2; explicit parameters + FlyWire runtime data)"),
                    "data": data,
                    **({"error": data.get("error")} if not data.get("success") else {}),
                }

            if any(keyword in task_lower for keyword in (
                "仿真", "模拟", "brian2", "run simulation", "spiking",
                "lif", "izhikevich", "adex",
            )):
                return {
                    "success": False,
                    "response": (
                        "Brian2 no longer fills missing values with hidden defaults. "
                        "Please choose a FlyWire root ID, model, parameter source, duration, "
                        "stimulation rate, connectivity threshold, and partner limit in the "
                        "Brian2 simulation panel. AdEx and Izhikevich also require all manual model parameters."
                    ),
                    "data": {"requires_explicit_simulation_parameters": True},
                }

            structured_operation = (context or {}).get("cave_operation")
            if structured_operation:
                return self.execute_cave_operation(
                    structured_operation,
                    task,
                    summarize_with_llm=bool((context or {}).get("summarize_structured_result", False)),
                )

            # --- CAVE 通用查询（脑区通路等）---
            cave_keywords = ["通路", "脑区", "cave", "使用cave", "分类", "递质",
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

            # --- Real FlyWire morphology visualization (fafbseg + Navis) ---
            visualization_keywords = (
                "3d", "visualize", "visualization", "connectivity", "mesh",
                "skeleton", "synapse", "mirror", "可视化", "形态", "展示",
                "骨架", "镜像", "突触",
            )
            if any(keyword in task_lower for keyword in visualization_keywords):
                root_ids = self._extract_ids(task)
                options = dict((context or {}).get("visualization", {}))
                if not root_ids and options.get("root_ids"):
                    root_ids = [int(value) for value in options["root_ids"]]
                if not root_ids and options.get("neuron_id"):
                    root_ids = [int(options["neuron_id"])]
                if not root_ids:
                    return {"success": False, "response": "未找到有效的 FlyWire root ID"}
                mode = options.get("mode")
                if not mode:
                    if "mirror" in task_lower or "镜像" in task_lower:
                        mode = "mirror"
                    elif "synapse" in task_lower or "突触" in task_lower:
                        mode = "synapses"
                    elif "skeleton" in task_lower or "骨架" in task_lower:
                        mode = "skeleton"
                    elif len(root_ids) > 1:
                        mode = "circuit"
                    else:
                        mode = "mesh"
                try:
                    from ..services.visualization_3d import get_visualization_service

                    result = get_visualization_service().visualize(
                        root_ids,
                        mode=mode,
                        dataset=options.get("dataset"),
                        materialization=options.get("materialization"),
                        lod=options.get("lod", 3),
                        mirror=bool(options.get("mirror", False)),
                        include_brain=bool(
                            options.get("include_brain", "whole brain" in task_lower or "全脑" in task_lower)
                        ),
                        neuropils=options.get("neuropils"),
                        export_png=bool(options.get("export_png", False)),
                    )
                except Exception as exc:
                    logger.error("FlyWire visualization exception: %s", exc)
                    return {"success": False, "response": f"FlyWire 可视化异常: {exc}"}
                if result.get("status") != "success":
                    return {
                        "success": False,
                        "response": f"FlyWire 可视化失败: {result.get('error', '未知错误')}",
                        "data": result,
                    }
                raw = (
                    f"已使用真实 FlyWire {result.get('representation')} 数据生成 {mode} 可视化。"
                    f" HTML: {result.get('html_path')}; PNG: {result.get('png_path') or '未生成'}。"
                    f" 数据集: {result.get('dataset')}, 物化版本: {result.get('materialization')}。"
                )
                return {"success": True, "response": raw, "data": result}

            # --- Neuroglancer link ---
            if "neuroglancer" in task_lower or "链接" in task_lower:
                neuron_id = self._extract_id(task)
                if neuron_id:
                    url = self.flywire_service.get_neuroglancer_url([neuron_id])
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

    @staticmethod
    def _extract_ids(text: str) -> list[int]:
        """Extract unique FlyWire-sized root IDs while preserving order."""
        import re

        values: list[int] = []
        for match in re.findall(r'(\d{15,})', text):
            value = int(match)
            if value not in values:
                values.append(value)
        return values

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
                    f"  投射候选神经元: {pathway['shared_neurons']:,}\n"
                    f"  数据源: FlyWire CAVE API ({pathway.get('table', 'fly_synapses_neuropil')})"
                )
                msg += f"\n  口径: {pathway.get('interpretation', pathway.get('method', 'CAVE server-filtered query'))}"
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

    def execute_cave_operation(
        self,
        operation: Dict[str, Any],
        original_query: str = "",
        summarize_with_llm: bool = False,
    ) -> Dict[str, Any]:
        """Execute a structured, read-only CAVE/Codex operation.

        Structured arguments make the LLM useful outside a short keyword list and
        prevent it from constructing arbitrary server queries.
        """
        name = str(operation.get("operation", "neuron_info")).lower()
        root_id = operation.get("root_id")
        threshold = max(1, int(operation.get("threshold", 5)))
        limit = max(1, min(int(operation.get("limit", 50)), 200))
        try:
            if name == "status":
                data = self.flywire_service.connection_status()
            elif name == "neuron_info":
                if not root_id:
                    raise ValueError("neuron_info requires root_id")
                data = self.flywire_service.get_neuron_info(int(root_id))
            elif name == "connectivity":
                if not root_id:
                    raise ValueError("connectivity requires root_id")
                direction = str(operation.get("direction", "both")).lower()
                data = {
                    "success": True,
                    "root_id": int(root_id),
                    "direction": direction,
                    **self.flywire_service.provenance,
                }
                if direction in {"both", "upstream"}:
                    upstream = self.flywire_service.get_upstream_partners(
                        int(root_id), threshold
                    )[:limit]
                    data["upstream"] = [item.__dict__ for item in upstream]
                if direction in {"both", "downstream"}:
                    downstream = self.flywire_service.get_downstream_partners(
                        int(root_id), threshold
                    )[:limit]
                    data["downstream"] = [item.__dict__ for item in downstream]
                if self.flywire_service._last_live_error:
                    data.update(get_codex_service().provenance)
                    data["live_cave_error"] = self.flywire_service._last_live_error
            elif name == "region_candidates":
                source_region = str(
                    operation.get("source_region") or operation.get("source_neuropil") or ""
                ).strip()
                target_region = str(
                    operation.get("target_region") or operation.get("target_neuropil") or ""
                ).strip()
                if not source_region or not target_region:
                    raise ValueError("region_candidates requires source_region and target_region")
                codex = get_codex_service()

                def find_region(region: str) -> dict[str, Any]:
                    exact = codex.search_neurons({"group": region}, limit=limit)
                    return exact if exact.get("returned", 0) else codex.search_neurons(text=region, limit=limit)

                source_result = find_region(source_region)
                target_result = find_region(target_region)
                data = {
                    "success": True,
                    "operation": "region_candidates",
                    "source_region": source_region,
                    "target_region": target_region,
                    "source_candidates": source_result.get("results", []),
                    "target_candidates": target_result.get("results", []),
                    "source_root_ids": [row.get("root_id") for row in source_result.get("results", [])],
                    "target_root_ids": [row.get("root_id") for row in target_result.get("results", [])],
                    "selection_required": True,
                    **codex.provenance,
                }
            elif name == "search_neurons":
                data = get_codex_service().search_neurons(
                    operation.get("filters"),
                    text=operation.get("text"),
                    limit=limit,
                )
            elif name == "annotation_stats":
                data = get_codex_service().annotation_stats(
                    str(operation.get("field", "super_class")),
                    operation.get("value"),
                )
            elif name == "neuropil_summary":
                source = operation.get("source_neuropil")
                if not source:
                    raise ValueError("neuropil_summary requires source_neuropil")
                data = self.flywire_service.query_neuropil_pathway(
                    str(source), operation.get("target_neuropil"), limit
                )
            elif name == "nt_distribution":
                source = operation.get("source_neuropil")
                if not source:
                    raise ValueError("nt_distribution requires source_neuropil")
                data = self.flywire_service.query_neuropil_nt_distribution(
                    str(source), operation.get("nt_type")
                )
            elif name == "list_tables":
                try:
                    tables = list(self.flywire_service.require_client().materialize.get_tables())
                    data = {"success": True, "tables": tables, **self.flywire_service.provenance}
                except Exception as exc:
                    data = {
                        "success": True,
                        "tables": list(get_codex_service().RESOURCE_PRODUCTS),
                        "live_cave_error": str(exc),
                        **get_codex_service().provenance,
                    }
            else:
                raise ValueError(f"Unsupported CAVE operation: {name}")

            succeeded = bool(data.get("success", True))
            source = data.get("data_source", "FlyWire CAVE/fafbseg")
            if name == "connectivity":
                up_count = len(data.get("upstream", []))
                down_count = len(data.get("downstream", []))
                top_rows = (data.get("upstream", []) + data.get("downstream", []))[:10]
                top_text = "；".join(
                    f"{row.get('partner_id')} ({row.get('synapse_count')} synapses, {row.get('nt_type') or 'NT unknown'})"
                    for row in top_rows
                )
                raw = (
                    f"查询完成：上游 {up_count} 个，下游 {down_count} 个。"
                    f"主要伙伴：{top_text or '无满足阈值的连接'}。数据源：{source}。"
                )
            elif name == "region_candidates":
                raw = (
                    f"未指定具体神经元 root ID。已从 {data['source_region']} 和 {data['target_region']} "
                    "检索真实候选，请先各选择一个 root ID，再继续查询连接。\n"
                    f"{data['source_region']} 候选：{', '.join(map(str, data['source_root_ids'])) or '未找到'}\n"
                    f"{data['target_region']} 候选：{', '.join(map(str, data['target_root_ids'])) or '未找到'}"
                )
            elif name == "search_neurons":
                preview = data.get("results", [])[:5]
                raw = (
                    f"找到 {data.get('count', 0)} 个匹配神经元，返回 {data.get('returned', 0)} 个。"
                    f"前几个结果：{preview}。数据源：{source}。"
                )
            elif name == "status":
                raw = (
                    "CAVE 实时连接正常。" if data.get("live_cave")
                    else "CAVE 实时入口不可用，已启用 FlyWire Codex 官方静态发布后备源；TLS 校验未关闭。"
                )
            elif name == "neuron_info":
                raw = f"神经元信息：{data.get('attributes', data)}。数据源：{source}。"
            else:
                raw = f"{name} 查询完成：{data}。数据源：{source}。"
            return {
                "success": succeeded,
                "response": (
                    self._nl_wrap(
                        original_query or name,
                        raw,
                        "(结构化 FlyWire CAVE/Codex 查询)",
                    )
                    if summarize_with_llm else raw
                ),
                "data": data,
                **({"error": data.get("error", "查询失败")} if not succeeded else {}),
            }
        except Exception as exc:
            logger.error("Structured CAVE operation failed: %s", exc, exc_info=True)
            return {
                "success": False,
                "error": str(exc),
                "response": f"FlyWire 查询失败：{exc}",
                "data": {"operation": operation},
            }
