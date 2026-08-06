"""
[🔴 核心] Agent 协调器 v3 — Function Calling 路由调度器
重要性: ⭐⭐⭐ (核心路由)
调用方: src/llm/api.py
调用链: api.py → Coordinator (LLM 选工具) → [对应 Agent]
功能: 通过 LLM Function Calling 检测用户意图，分派到对应 Agent
"""
from typing import Optional, Dict, Any, Callable
from pathlib import Path
import json
import re
import time

from .neuroscience_agent import NeuroscienceAgent
from .flywire_agent import FlyWireAgent
from .chat_agent import ChatAgent
from ..llm.client import get_llm_client
from ..tools.definitions import get_tool_definitions
from ..utils.config import settings
from ..utils.logger import logger


# Agent 名称 → Agent 类的映射，用于 _run_agent
_AGENT_MAP = {
    "nl2sql": NeuroscienceAgent,
    "flywire_query": FlyWireAgent,
    "run_simulation": FlyWireAgent,
    "cave_query": FlyWireAgent,
    "visualize_neuron": FlyWireAgent,
    "chat": ChatAgent,
}

_TOOL_TO_AGENT = {
    "nl2sql": "nl2sql",
    "flywire_query": "flywire",
    "run_simulation": "flywire",
    "cave_query": "flywire",
    "visualize_neuron": "flywire",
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
        # RAG/Chroma rule seeding is intentionally kept out of the request path.
        # Every user request is routed by the LLM first, then executed once by the
        # selected business chain.
        logger.info("Coordinator v4 (LLM-first direct routing, RAG hot path disabled) 初始化完成")

    @staticmethod
    def _seed_rules() -> None:
        """RAG rule seeding is disabled in the lightweight routing mode."""
        return

    def _get_agent(self, name: str):
        """获取或延迟初始化指定名称的 Agent 实例。

        Args:
            name: Agent 名称，可选 "nl2sql", "flywire", "chat"

        Returns:
            BaseAgent 子类实例
        """
        if name not in self._agents:
            if name == "nl2sql":
                self._agents[name] = NeuroscienceAgent()
            elif name == "flywire":
                self._agents[name] = FlyWireAgent()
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
        error_indicators = ["报错", "失败", "出错", "failed", "exception", "traceback"]
        if any(indicator in response.lower() for indicator in error_indicators):
            return f"回复疑似包含错误: {response[:150]}"

        # 5. SQL 查询返回空结果（共 0 条记录）
        if "共 0 条记录" in response:
            return "SQL 查询执行成功但返回 0 条记录，请尝试不同的查询策略"

        return None  # 满意

    @staticmethod
    def _multi_step_system_prompt() -> str:
        """多步工具调用的系统提示词。"""
        return """你是一位果蝇神经科学 AI 助手。你必须理解上下文并通过工具执行用户要求，而不是只描述做法。

关键规则：
1. 涉及 FlyWire 神经元、连接、突触、脑区、递质、注释或统计时，优先调用 cave_query；只有用户明确要求本地表时才用 nl2sql。
2. CAVE 工具内部会在实时服务不可用时使用 FlyWire Codex 官方发布数据，不要自行伪造或猜测数值。
3. 结合最近对话解析“它、这个神经元、继续、上一个”等指代；工具参数要沿用上下文中的 root ID、脑区和模型。
4. 尽可能用 1-3 步完成任务；需要多个独立数据时可以并行调用工具。
5. 工具返回的 structured_data 是事实来源。回答时说明数据源、版本/快照以及实时或静态属性。
6. 工具失败时解释具体失败点，并给出可执行的替代动作；不要循环调用同一失败工具。
7. 用户询问概念或开放问题时直接给出有帮助的神经科学回答，不得因“不在案例中”拒答。
8. 最多执行 8 步，收集到足够信息后立即总结。
"""

    @staticmethod
    def _resolve_followup_query(query: str, context: Dict[str, Any]) -> str:
        """Attach the latest concrete entities to short follow-up requests."""
        history = context.get("history_messages", [])
        if not history:
            return query
        history_text = "\n".join(
            str(message.get("content", ""))
            for message in history
            if isinstance(message, dict)
        )
        additions: list[str] = []
        if not re.search(r"\d{15,}", query):
            ids = re.findall(r"\d{15,}", history_text)
            if ids and any(
                marker in query.lower()
                for marker in (
                    "它", "这个", "该神经元", "上一个", "继续", "下游", "上游",
                    "位置", "信息", "连接", "突触", "可视化", "仿真", "root",
                    "it", "that", "same", "previous", "downstream", "upstream",
                )
            ):
                additions.append(f"上下文 root ID: {ids[-1]}")
        region_pattern = r"(?<![A-Z0-9_])([A-Z]{2,}(?:_[LR])?)(?![A-Z0-9_])"
        if not re.search(region_pattern, query):
            regions = re.findall(region_pattern, history_text)
            if regions and any(marker in query for marker in ("该脑区", "这个脑区", "那里", "继续")):
                additions.append(f"上下文脑区: {regions[-1]}")
        return f"{query}（{'；'.join(additions)}）" if additions else query

    @staticmethod
    def _direct_response(
        result: Dict[str, Any], agent_used: str, session_id: Optional[str]
    ) -> Dict[str, Any]:
        success = bool(result.get("success", True))
        return {
            "status": "success" if success else "error",
            "success": success,
            "response": result.get("response", result.get("error", "")),
            "data": result.get("data"),
            "error": result.get("error") if not success else None,
            "session_id": session_id,
            "agent_used": agent_used,
        }

    @staticmethod
    def _infer_cave_operation(query: str) -> Optional[Dict[str, Any]]:
        """Map unambiguous natural-language requests to structured CAVE calls."""
        q = query.lower()
        ids = re.findall(r"\d{15,}", query)
        root_id = int(ids[-1]) if ids else None
        if any(marker in q for marker in ("cave状态", "cave连接", "连接状态", "服务状态")):
            return {"operation": "status"}
        if root_id and any(
            marker in q for marker in ("上游", "下游", "伙伴", "连接", "突触", "connectivity", "upstream", "downstream")
        ):
            direction = "both"
            if "上游" in q or "upstream" in q:
                direction = "upstream"
            elif "下游" in q or "downstream" in q:
                direction = "downstream"
            return {
                "operation": "connectivity",
                "root_id": root_id,
                "direction": direction,
                "threshold": 5,
                "limit": 50,
            }
        if root_id:
            return {"operation": "neuron_info", "root_id": root_id}
        if any(marker in q for marker in ("查找", "查询", "搜索", "筛选", "列出", "find", "search")):
            filters: Dict[str, str] = {}
            for field in (
                "nt_type", "super_class", "class", "sub_class", "cell_type",
                "hemibrain_type", "side", "flow", "nerve",
            ):
                match = re.search(
                    rf"(?<![A-Za-z0-9_]){re.escape(field)}\s*(?:为|是|=|:|：)\s*([A-Za-z0-9_./+-]+)",
                    query,
                    flags=re.IGNORECASE,
                )
                if match:
                    filters[field] = match.group(1)
            aliases = {
                "nt_type": ("神经递质", "递质类型"),
                "super_class": ("神经元大类", "超类"),
                "cell_type": ("细胞类型",),
                "side": ("侧别",),
            }
            for field, names in aliases.items():
                if field in filters:
                    continue
                for alias in names:
                    match = re.search(
                        rf"{alias}\s*(?:为|是|=|:|：)\s*([A-Za-z0-9_./+-]+)",
                        query,
                        flags=re.IGNORECASE,
                    )
                    if match:
                        filters[field] = match.group(1)
                        break
            if filters:
                limit_match = re.search(
                    r"(?:前|top\s*)(\d+)|(?:列出|返回|显示)\s*(\d+)\s*个",
                    q,
                    flags=re.IGNORECASE,
                )
                limit = int(next(group for group in limit_match.groups() if group)) if limit_match else 20
                return {
                    "operation": "search_neurons",
                    "filters": filters,
                    "limit": max(1, min(limit, 200)),
                }
        regions = []
        for region in re.findall(
            r"(?<![A-Z0-9_])([A-Z]{2,}(?:_[LR])?)(?![A-Z0-9_])", query
        ):
            if region not in {"CAVE", "GABA", "GLUT", "ACH", "DOP", "SER", "OCT"} and region not in regions:
                regions.append(region)
        if regions and any(marker in q for marker in ("递质", "gaba", "glut", "ach", "多巴胺", "neurotransmitter")):
            nt_type = next(
                (name for name in ("GABA", "GLUT", "ACH", "DOP", "SER", "OCT") if name.lower() in q),
                None,
            )
            return {
                "operation": "nt_distribution",
                "source_neuropil": regions[0],
                **({"nt_type": nt_type} if nt_type else {}),
            }
        if regions:
            return {
                "operation": "neuropil_summary",
                "source_neuropil": regions[0],
                **({"target_neuropil": regions[1]} if len(regions) > 1 else {}),
            }
        if any(marker in q for marker in ("分类统计", "annotation统计", "注释统计")):
            field = next(
                (name for name in ("super_class", "class", "sub_class", "side", "flow", "nt_type") if name in q),
                "super_class",
            )
            return {"operation": "annotation_stats", "field": field}
        return None

    def _process_with_multi_step(
        self,
        query: str,
        context: Dict[str, Any],
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """多步工具调用：LLM 分步决策 → 执行 → 结果喂回 → LLM 再决策。

        Args:
            query: 用户原始输入
            context: 上下文
            session_id: 会话 ID

        Returns:
            dict: {status, response, ...}
        """
        llm = get_llm_client()
        max_steps = 8  # 复杂任务（如查数据→仿真→总结）可能需要更多步

        # 初始化消息列表
        messages = [{"role": "system", "content": self._multi_step_system_prompt()}]

        # 注入历史对话
        history = context.get("history_messages", [])
        if history:
            messages.extend(history)

        # 注入数据源偏好
        preferred_source = context.get("preferred_source")
        user_query = query
        if preferred_source:
            user_query = query

        messages.append({"role": "user", "content": user_query})

        # 记录已调用的工具名称，用于检测重复调用
        called_tools_history = []
        tool_results: list[Dict[str, Any]] = []

        def collected_data() -> Optional[Dict[str, Any]]:
            """Expose real tool output to API/UI instead of returning prose only."""
            if not tool_results:
                return None
            if len(tool_results) == 1 and isinstance(tool_results[0]["data"], dict):
                data = dict(tool_results[0]["data"])
                data["tool_trace"] = [{
                    "tool": tool_results[0]["tool"],
                    "arguments": tool_results[0]["arguments"],
                }]
                return data
            return {"tool_results": tool_results}

        for step in range(max_steps):
            logger.info(f"  多步调用 — 第 {step + 1}/{max_steps} 步")

            # 如果已经 >= 4 步且 LLM 一直在调用工具，注入 "强制总结" 提示
            if step >= 4:
                # 检查是否连续调用工具（没有直接回答）
                if len(called_tools_history) >= 4:
                    force_summary_msg = (
                        "【系统提示】你已经执行了多步工具调用，现在信息已经足够。"
                        "请立即根据已有信息给出最终回答，不要再调用任何工具。"
                    )
                    messages.append({"role": "system", "content": force_summary_msg})
                    msg = llm.chat_with_tools(messages, tools=None)  # 不给工具，强制 LLM 直接回答
                    if msg and msg.content:
                        final_response = msg.content
                        return {
                            "status": "success",
                            "response": final_response,
                            "data": collected_data(),
                            "session_id": session_id,
                            "agent_used": "multi_step",
                        }
                    # 如果 LLM 仍然拒绝回答，回退到错误消息
                    return {
                        "status": "error",
                        "response": "处理步骤过多，请简化您的问题（最多 8 步）",
                        "session_id": session_id,
                        "agent_used": "multi_step",
                    }

            msg = llm.chat_with_tools(messages, tools=self._tools)

            if msg is None:
                return {"status": "error", "response": "LLM 调用失败", "session_id": session_id}

            # LLM 直接回答，不调工具 → 结束
            if not msg.tool_calls:
                logger.info(f"  多步调用完成，LLM 直接回答")
                final_response = msg.content or "处理完成。"
                return {
                    "status": "success",
                    "response": final_response,
                    "data": collected_data(),
                    "session_id": session_id,
                    "agent_used": "multi_step",
                }

            # 先把 LLM 的回复（含 tool_calls）加入消息列表
            messages.append(msg)

            # 执行 LLM 选择的每个工具
            for tc in msg.tool_calls:
                tool_name = tc.function.name
                args = json.loads(tc.function.arguments)
                logger.info(f"    执行工具: {tool_name}, 参数: {args}")
                called_tools_history.append(tool_name)

                agent_key = _TOOL_TO_AGENT.get(tool_name, "chat")
                agent = self._get_agent(agent_key)

                result = self._run_agent_once(agent, tool_name, query, context, args)
                if result.get("data") is not None:
                    tool_results.append({
                        "tool": tool_name,
                        "arguments": args,
                        "data": result.get("data"),
                    })

                # 将工具执行结果喂回给 LLM
                result_payload = {
                    "success": result.get("success", True),
                    "summary": result.get("response", ""),
                    "structured_data": result.get("data"),
                    "error": result.get("error"),
                }
                result_content = json.dumps(
                    result_payload, ensure_ascii=False, default=str
                )
                # 去除容易导致编码问题的特殊字符（emoji等）
                result_clean = result_content.replace('🟢', '[绿]').replace('🔴', '[红]').replace('🟡', '[黄]')
                result_clean = result_clean.replace('✅', '[是]').replace('❌', '[否]').replace('⏹', '[停]')
                result_clean = result_clean.replace('📊', '[图]').replace('📁', '[夹]').replace('🧬', '[DNA]')
                result_clean = result_clean.replace('💬', '[聊]').replace('⚙️', '[设]').replace('🔹', '*')
                result_clean = result_clean.replace('●', '*').replace('○', '*')
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": str(result_clean)[:12000],
                })

            # 检测重复工具调用：如果同一个工具被调用了 2 次以上，强制推进
            if len(called_tools_history) >= 2:
                last_two = called_tools_history[-2:]
                if len(last_two) == 2 and last_two[0] == last_two[1]:
                    logger.warning(f"  检测到重复工具调用 {last_two[0]}，强制 LLM 总结")
                    messages.append({
                        "role": "system",
                        "content": f"【注意】你已经连续两次调用了 {last_two[0]} 工具。"
                        f"请立即根据已有信息给出最终回答，不要再调用这个工具。"
                    })

        # 超过最大步数
        return {
            "status": "error",
            "response": "处理步骤过多，请简化您的问题（最多 8 步）",
            "session_id": session_id,
            "agent_used": "multi_step",
        }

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
        elif tool_name == "cave_query" and agent_key == "flywire":
            if not args.get("operation"):
                args = self._infer_cave_operation(query) or {
                    "operation": "search_neurons",
                    "text": query,
                    "limit": 20,
                }
            elif args.get("operation") == "search_neurons" and not args.get("filters") and not args.get("text"):
                args["text"] = query
            # A region-to-region request without a concrete root ID must first
            # return real candidate IDs; never pass it to root-based connectivity.
            if not args.get("root_id") and args.get("operation") in {"connectivity", "neuropil_summary"}:
                regions = []
                for region in re.findall(
                    r"(?<![A-Z0-9_])([A-Z]{2,}(?:_[LR])?)(?![A-Z0-9_])", query
                ):
                    if region not in {"CAVE", "GABA", "GLUT", "ACH", "DOP", "SER", "OCT"} and region not in regions:
                        regions.append(region)
                if len(regions) >= 2:
                    args = {
                        "operation": "region_candidates",
                        "source_region": regions[0],
                        "target_region": regions[1],
                        "limit": args.get("limit", 20),
                    }
            cave_context = dict(context)
            cave_context["cave_operation"] = args
            return agent.execute(query, cave_context)
        elif tool_name == "run_simulation" and agent_key == "flywire":
            missing = self._missing_simulation_fields(args)
            if missing:
                return {
                    "success": False,
                    "response": (
                        "Brian2 仿真不会自动补默认值。请补充这些显式参数后再运行："
                        + "、".join(missing)
                    ),
                    "data": {
                        "requires_explicit_simulation_parameters": True,
                        "missing_fields": missing,
                        "received_arguments": args,
                    },
                    "error": "missing explicit Brian2 simulation parameters",
                }
            simulation_context = dict(context)
            simulation_context["simulation"] = args
            return agent.execute(query, simulation_context)
        elif tool_name == "visualize_neuron" and agent_key == "flywire":
            if not args.get("neuron_id") and not args.get("root_ids"):
                ids = [int(value) for value in re.findall(r"\d{15,}", query)]
                if ids:
                    args["neuron_id"] = ids[0]
                    args["root_ids"] = ids[:20]
            q_lower = query.lower()
            if "lod" not in q_lower and not any(marker in query for marker in ("高清", "高精度", "精细")):
                args["lod"] = 3
            if not any(
                marker in q_lower
                for marker in ("png", "screenshot", "static", "export")
            ) and not any(marker in query for marker in ("截图", "静态图", "图片", "导出")):
                args["export_png"] = False
            else:
                args.setdefault("export_png", False)
            nid = args.get("neuron_id", "")
            root_ids = args.get("root_ids") or ([nid] if nid else [])
            visualization_context = dict(context)
            visualization_context["visualization"] = {**args, "root_ids": root_ids}
            mode = args.get("mode", "mesh")
            enhanced_query = f"3D {mode} {' '.join(map(str, root_ids))}" if root_ids else query
            return agent.execute(enhanced_query, visualization_context)
        else:
            return agent.execute(query, context)

    @staticmethod
    def _json_for_prompt(value: Any, limit: int = 12000) -> str:
        """Serialize structured tool output for the final LLM pass."""
        try:
            text = json.dumps(value, ensure_ascii=False, default=str, indent=2)
        except Exception:
            text = str(value)
        return text[:limit]

    def _finalize_chain_response(
        self,
        query: str,
        result: Dict[str, Any],
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Run the required final LLM pass after a business chain completes."""
        if not result:
            return result

        agent_used = result.get("agent_used") or ""

        metadata = dict(result.get("metadata") or {})
        if metadata.get("final_llm_applied"):
            return result

        llm = get_llm_client()
        if not getattr(llm, "client", None) and llm.__class__.__module__.startswith("src."):
            metadata["final_llm_applied"] = False
            metadata["final_llm_skipped"] = "LLM client is not configured"
            result["metadata"] = metadata
            return result

        history = [
            message for message in context.get("history_messages", [])
            if isinstance(message, dict)
            and message.get("role") in {"user", "assistant", "system"}
            and isinstance(message.get("content"), str)
        ][-8:]
        raw_payload = {
            "agent_used": agent_used,
            "status": result.get("status"),
            "success": result.get("success", True),
            "raw_response": result.get("response", ""),
            "error": result.get("error"),
            "structured_data": result.get("data"),
        }
        messages = [
            {
                "role": "system",
                "content": (
                    "你是果蝇神经科学 AI 助手。现在已经完成工具链执行，"
                    "请只基于给定结果做最后回答：像正常对话一样自然、简洁、专业；"
                    "把结构化结果翻译成用户能直接看懂的中文，不要输出 JSON、代码块、字段名堆砌或调试信息；"
                    "保留关键数值、数据源、失败原因和下一步建议；不要编造工具结果中没有的数据。"
                ),
            },
            *history,
            {
                "role": "user",
                "content": (
                    f"用户问题：{query}\n\n"
                    f"业务链执行结果：\n{self._json_for_prompt(raw_payload)}\n\n"
                    "请生成最终给用户看的中文回答。"
                ),
            },
        ]
        try:
            final_text = llm.chat(messages)
        except Exception as exc:
            logger.warning("Final LLM synthesis failed: %s", exc)
            metadata["final_llm_applied"] = False
            metadata["final_llm_error"] = str(exc)
            result["metadata"] = metadata
            return result
        if final_text and final_text.strip():
            result["response"] = final_text.strip()
            metadata["final_llm_applied"] = True
        result["metadata"] = metadata
        return result

    @staticmethod
    def _routing_system_prompt() -> str:
        """Prompt used for the single LLM routing decision."""
        return (
            "你是 NeuroSystem 的链路路由器。每次只做一件事：根据用户问题选择一个最合适的工具，"
            "并提取必要参数；不要直接回答用户。\n\n"
            "可选工具与边界：\n"
            "- chat：寒暄、概念解释、项目能力说明、参数不足的请求。\n"
            "- nl2sql：用户明确要求本地 MySQL/SQL/表/记录数/字段统计时使用。\n"
            "- cave_query：FlyWire/CAVE/Codex 的神经元、连接、突触、脑区、递质、注释、统计查询。\n"
            "  若用户只模糊描述两个脑区之间的连接（例如‘AL 到 MB 的连接’），但没有给出 root ID，"
            "  必须选择 cave_query 的 operation=region_candidates，并提取 source_region 与 target_region；"
            "  先返回真实元数据中的候选 root ID，让用户选择后再执行 connectivity，禁止编造 ID。\n"
            "- visualize_neuron：3D、mesh、skeleton、synapses、mirror、circuit、Neuroglancer/可视化请求。\n"
            "- run_simulation：只有用户已显式给出 root_id、模型、参数来源、时长、刺激频率、连接阈值、伙伴上限、dt，"
            "且 manual 参数完整时才选择；缺任何一项请选 chat 并要求补充，禁止偷偷补默认值。\n\n"
            "路由原则：优先理解上下文中的 root ID 和指代；UI 的 source/mode 只是偏好提示，不是强制路由；"
            "涉及真实数据必须选择数据或可视化/仿真工具，不能编造数据。必须通过 tool_call 返回一个工具。"
        )

    @staticmethod
    def _tool_call_name(tool_call: Any) -> str:
        return str(getattr(getattr(tool_call, "function", None), "name", "") or "chat")

    @staticmethod
    def _tool_call_arguments(tool_call: Any) -> Dict[str, Any]:
        raw = getattr(getattr(tool_call, "function", None), "arguments", "{}") or "{}"
        try:
            args = json.loads(raw)
            return args if isinstance(args, dict) else {}
        except Exception as exc:
            logger.warning("LLM route arguments parse failed: %s; raw=%r", exc, raw)
            return {}

    @staticmethod
    def _agent_used_for_tool(tool_name: str) -> str:
        return {
            "nl2sql": "nl2sql",
            "flywire_query": "flywire",
            "cave_query": "flywire_cave",
            "visualize_neuron": "flywire_viz",
            "run_simulation": "flywire_simulation",
            "chat": "chat",
        }.get(tool_name, "chat")

    @staticmethod
    def _task_type_for_tool(tool_name: str) -> str:
        return {
            "nl2sql": "data_query",
            "flywire_query": "data_query",
            "cave_query": "data_query",
            "visualize_neuron": "visualization",
            "run_simulation": "code_generation",
            "chat": "general",
        }.get(tool_name, "general")

    @staticmethod
    def _missing_simulation_fields(args: Dict[str, Any]) -> list[str]:
        required = [
            "root_id",
            "model_type",
            "parameter_source",
            "duration_ms",
            "stimulation_rate_hz",
            "connectivity_threshold",
            "partner_limit",
            "dt_ms",
        ]
        missing = [key for key in required if args.get(key) in (None, "")]
        if str(args.get("parameter_source", "")).lower() == "manual" and not args.get("model_parameters"):
            missing.append("model_parameters")
        return missing

    def _route_with_llm(
        self,
        query: str,
        context: Dict[str, Any],
        source: Optional[str] = None,
        mysql_table: Optional[str] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Ask the LLM to select exactly one business chain/tool."""
        llm = get_llm_client()
        history = [
            message for message in context.get("history_messages", [])
            if isinstance(message, dict)
            and message.get("role") in {"user", "assistant", "system"}
            and isinstance(message.get("content"), str)
        ][-6:]
        hint_payload = {
            "preferred_source": source or context.get("preferred_source") or "auto",
            "mysql_table": mysql_table or context.get("mysql_table") or "new",
            "mode_hint": mode or context.get("mode_hint") or "auto",
        }
        messages = [
            {"role": "system", "content": self._routing_system_prompt()},
            *history,
            {
                "role": "user",
                "content": (
                    f"用户问题：{query}\n\n"
                    f"路由偏好提示（仅供判断，不得绕过 LLM）："
                    f"{json.dumps(hint_payload, ensure_ascii=False)}"
                ),
            },
        ]
        try:
            msg = llm.chat_with_tools(messages, tools=self._tools)
            if msg is not None and getattr(msg, "tool_calls", None):
                tool_call = msg.tool_calls[0]
                tool_name = self._tool_call_name(tool_call)
                if tool_name not in _TOOL_TO_AGENT:
                    tool_name = "chat"
                args = self._tool_call_arguments(tool_call)
                if tool_name == "chat":
                    args.setdefault("message", query)
                return {
                    "tool": tool_name,
                    "arguments": args,
                    "fallback": False,
                    "reason": (getattr(msg, "content", "") or "")[:500],
                }
            logger.warning("LLM route returned no tool_call; falling back to chat")
            return {
                "tool": "chat",
                "arguments": {"message": query},
                "fallback": True,
                "reason": "LLM returned no tool_call",
            }
        except Exception as exc:
            logger.warning("LLM route failed; falling back to chat: %s", exc)
            return {
                "tool": "chat",
                "arguments": {"message": query},
                "fallback": True,
                "reason": f"LLM route failed: {exc}",
            }

    def _execute_route_decision(
        self,
        query: str,
        context: Dict[str, Any],
        session_id: Optional[str],
        decision: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Execute the single tool selected by the LLM router."""
        tool_name = str(decision.get("tool") or "chat")
        if tool_name not in _TOOL_TO_AGENT:
            tool_name = "chat"
        args = dict(decision.get("arguments") or {})
        agent_key = _TOOL_TO_AGENT.get(tool_name, "chat")
        agent = self._get_agent(agent_key)
        result = self._run_agent_once(agent, tool_name, query, context, args)
        response = self._direct_response(
            result,
            self._agent_used_for_tool(tool_name),
            session_id,
        )
        if result.get("sql"):
            response["sql"] = result["sql"]
        response["task_type"] = result.get("task_type") or self._task_type_for_tool(tool_name)
        return response

    def process_query(
        self,
        query: str,
        session_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        source: Optional[str] = None,
        mysql_table: Optional[str] = None,
        mode: Optional[str] = None,
        progress_callback: Optional[Callable[[str, str], None]] = None,
    ) -> Dict[str, Any]:
        """Process a user query with mandatory LLM-first routing.

        Flow:
          1. Normalize current session context only (no vector/RAG retrieval).
          2. Ask the LLM router to choose exactly one tool/chain.
          3. Execute the selected chain once and return its structured data.

        The old direct keyword router, multi-step tool loop, final LLM synthesis,
        MemoryStore.query(), and MemoryStore.save() are intentionally not used on
        this hot path to keep latency predictable and to honor the LLM-first
        routing requirement.
        """
        logger.info(f"Coordinator v4 LLM-first 路由查询: {query[:50]}...")
        wall_timestamp = time.time()
        total_start = time.perf_counter()
        timings_ms: Dict[str, float] = {}
        route_decision: Dict[str, Any] = {}

        def report(stage: str, message: str) -> None:
            if progress_callback:
                try:
                    progress_callback(stage, message)
                except Exception:
                    logger.debug("Progress callback failed", exc_info=True)

        try:
            context = dict(context or {})
            if mysql_table:
                context["mysql_table"] = mysql_table
            if mode and mode != "auto":
                context["mode_hint"] = mode

            provided_history = [
                message for message in context.get("history_messages", [])
                if isinstance(message, dict)
                and message.get("role") in {"user", "assistant", "system"}
                and isinstance(message.get("content"), str)
            ][-12:]
            context["history_messages"] = provided_history
            context["session_id"] = session_id

            resolved_query = self._resolve_followup_query(query, context)
            if source and source != "auto":
                context["preferred_source"] = source
                logger.info("  [路由偏好] source=%s", source)

            report("routing", "LLM 正在判断问题并选择处理链路")
            route_start = time.perf_counter()
            route_decision = self._route_with_llm(
                resolved_query,
                context,
                source=source,
                mysql_table=mysql_table,
                mode=mode,
            )
            timings_ms["route_ms"] = round((time.perf_counter() - route_start) * 1000, 2)
            logger.info(
                "  [LLM 路由] tool=%s args=%s fallback=%s",
                route_decision.get("tool"),
                route_decision.get("arguments"),
                route_decision.get("fallback"),
            )

            tool_name = str(route_decision.get("tool") or "chat")
            execution_message = {
                "nl2sql": "正在生成查询并从数据库提取数据",
                "cave_query": "正在从 FlyWire / CAVE 提取神经科学数据",
                "visualize_neuron": "正在提取形态数据并生成三维可视化",
                "run_simulation": "正在准备并运行 Brian2 神经仿真",
                "chat": "正在生成对话回答",
            }.get(tool_name, "正在执行所选工具链")
            report("extracting", execution_message)
            exec_start = time.perf_counter()
            result = self._execute_route_decision(
                resolved_query,
                context,
                session_id,
                route_decision,
            )
            timings_ms["execution_ms"] = round((time.perf_counter() - exec_start) * 1000, 2)

            report("formatting", "正在将执行结果整理为可读回答")
            finalize_start = time.perf_counter()
            result = self._finalize_chain_response(resolved_query, result, context)
            timings_ms["final_llm_ms"] = round((time.perf_counter() - finalize_start) * 1000, 2)
            timings_ms["total_ms"] = round((time.perf_counter() - total_start) * 1000, 2)
            report("complete", "查询、数据提取与回答整理已完成")

            if result:
                metadata = dict(result.get("metadata") or {})
                metadata.update({
                    "llm_first_routing": True,
                    "rag_enabled": False,
                    "route_decision": {
                        "tool": route_decision.get("tool"),
                        "arguments": route_decision.get("arguments") or {},
                        "fallback": bool(route_decision.get("fallback", False)),
                        "reason": route_decision.get("reason", ""),
                    },
                    "timings_ms": timings_ms,
                    "source_hint": source or "auto",
                    "mysql_table": mysql_table,
                    "mode_hint": mode or "auto",
                })
                result["metadata"] = metadata
                result["session_id"] = session_id
                result["timestamp"] = wall_timestamp
                result["status"] = result.get(
                    "status",
                    "success" if result.get("success", True) else "error",
                )
                result.setdefault("success", result["status"] == "success")

            logger.info(
                "Coordinator v4 完成: tool=%s agent=%s timings=%s",
                route_decision.get("tool"),
                (result or {}).get("agent_used"),
                timings_ms,
            )
            return result or {
                "status": "error",
                "success": False,
                "response": "处理失败（无结果）",
                "metadata": {
                    "llm_first_routing": True,
                    "rag_enabled": False,
                    "route_decision": route_decision,
                    "timings_ms": timings_ms,
                },
            }

        except Exception as e:
            timings_ms["total_ms"] = round((time.perf_counter() - total_start) * 1000, 2)
            logger.error(f"Coordinator 处理失败: {e}", exc_info=True)
            return {
                "status": "error",
                "success": False,
                "response": f"处理失败: {str(e)}",
                "session_id": session_id,
                "agent_used": None,
                "timestamp": wall_timestamp,
                "metadata": {
                    "llm_first_routing": True,
                    "rag_enabled": False,
                    "route_decision": route_decision,
                    "timings_ms": timings_ms,
                },
            }

    def _try_direct_route(
        self,
        query: str,
        context: Dict[str, Any],
        session_id: Optional[str] = None,
        source: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """尝试直接路由：通过关键词检测明确意图，跳过多步 LLM 循环。

        Returns:
            dict 如果路由成功
            None 如果意图不明确，需要多步循环
        """
        q = query.lower().strip()

        # 概念/开放问答优先交给 ChatAgent，避免“什么是突触”被误判为数据查询。
        chat_keywords = ["什么是", "解释", "介绍", "概念", "定义", "含义",
                         "what", "what is", "explain", "describe",
                         "你好", "hello", "hi", "help", "帮助", "能力", "可以做什么", "为什么", "如何理解"]
        data_markers = ["多少", "统计", "查询", "查找", "列出", "上游", "下游", "root", "cave", "flywire", "720575"]
        if any(kw in q for kw in chat_keywords) and not any(kw in q for kw in data_markers):
            agent = self._get_agent("chat")
            return self._direct_response(agent.execute(query, context), "chat", session_id)

        # ── 仿真关键词 → 直接路由到 FlyWireAgent ────────────
        sim_keywords = ["仿真", "模拟", "lif", "izhikevich", "adex", "brian2",
                       "spiking", "发放", "神经元模型", "run simulation"]
        if any(kw in q for kw in sim_keywords):
            logger.info(f"  [直接路由] 检测到仿真意图")
            agent = self._get_agent("flywire")
            result = agent.execute(query, context)
            return self._direct_response(result, "flywire_simulation", session_id)

        # ── 3D/可视化关键词 → 直接路由到 FlyWireAgent ───────
        viz_keywords = ["3d", "可视化", "visualize", "neuroglancer", "三维",
                       "形态", "skeleton", "mesh"]
        if any(kw in q for kw in viz_keywords):
            logger.info(f"  [直接路由] 检测到可视化意图")
            agent = self._get_agent("flywire")
            result = agent.execute(query, context)
            return self._direct_response(result, "flywire_viz", session_id)

        # FlyWire/CAVE is the default scientific data path. Local SQL is opt-in.
        cave_keywords = [
            "cave", "flywire", "神经元", "神经元信息", "上游", "下游",
            "突触", "突触前", "突触后", "伙伴", "连接组", "脑区", "递质",
            "gaba", "ach", "glut", "分类", "cell_type", "super_class",
            "root id", "7205759406", "通路", "neuropil", "annotation",
        ]
        explicit_mysql = source == "mysql" or any(
            marker in q for marker in ("mysql", "本地表", "数据库表", "sql", "表有多少", "多少条记录")
        )
        if (source == "cave" or any(kw in q for kw in cave_keywords)) and not explicit_mysql:
            operation = self._infer_cave_operation(query)
            if operation:
                logger.info("  [直接路由] CAVE-first 结构化查询: %s", operation)
                agent = self._get_agent("flywire")
                cave_context = dict(context)
                cave_context["cave_operation"] = operation
                result = agent.execute(query, cave_context)
                return self._direct_response(result, "flywire_cave", session_id)
            logger.info("  [CAVE-first] 复杂意图交由多步工具规划")

        # ── SQL/数据库查询关键词 → 直接路由到 NeuroscienceAgent ──
        sql_keywords = ["表", "记录", "条", "count", "统计", "数量", "多少",
                       "连接", "突触", "神经元", "gaba", "ach", "glut",
                       "脑区", "半脑", "类型", "神经递质", "nt_type",
                       "pre_pt", "post_pt", "root_id"]
        sql_intent_count = sum(1 for kw in sql_keywords if kw in q)
        if explicit_mysql or (sql_intent_count >= 2 and source == "mysql"):
            logger.info(f"  [直接路由] 检测到数据库查询意图 (匹配{sql_intent_count}个关键词)")
            agent = self._get_agent("nl2sql")
            result = agent.execute(query, context)
            if result.get("success", True):
                return {
                    "status": "success",
                    "response": result.get("response", ""),
                    "session_id": session_id,
                    "agent_used": "nl2sql",
                }

        # ── CAVE/FlyWire 神经元查询 → 直接路由到 FlyWireAgent ──
        # ── 其余常识/概念问答 → 直接路由到 ChatAgent ────────
        if any(kw in q for kw in chat_keywords):
            logger.info(f"  [直接路由] 检测到常识问答")
            agent = self._get_agent("chat")
            result = agent.execute(query, context)
            if result.get("success", True):
                return {
                    "status": "success",
                    "response": result.get("response", ""),
                    "session_id": session_id,
                    "agent_used": "chat",
                }

        # 意图不明确 → 返回 None，走多步循环
        logger.info(f"  [直接路由] 意图不明确，回退到多步调用")
        return None

    def get_agent_status(self) -> Dict[str, Any]:
        status = {}
        for name, agent in self._agents.items():
            status[name] = {"name": agent.name, "tools": agent.list_tools(), "status": "active"}
        for name in ["nl2sql", "flywire", "chat"]:
            if name not in status:
                status[name] = {"name": name, "tools": [], "status": "lazy"}
        return {"agents": status}
