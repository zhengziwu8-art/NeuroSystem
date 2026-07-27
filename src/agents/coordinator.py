"""
[🔴 核心] Agent 协调器 v3 — Function Calling 路由调度器
重要性: ⭐⭐⭐ (核心路由)
调用方: src/llm/api.py
调用链: api.py → Coordinator (LLM 选工具) → [对应 Agent]
功能: 通过 LLM Function Calling 检测用户意图，分派到对应 Agent
"""
from typing import Optional, Dict, Any
from pathlib import Path
import json
import re

from .neuroscience_agent import NeuroscienceAgent
from .flywire_agent import FlyWireAgent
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
                        try:
                            self.memory_store.save(query, final_response)
                        except Exception as e:
                            logger.warning(f"记忆保存失败: {e}")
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
                # 保存记忆
                try:
                    self.memory_store.save(query, final_response)
                except Exception as e:
                    logger.warning(f"记忆保存失败: {e}")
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
            cave_context = dict(context)
            cave_context["cave_operation"] = args
            return agent.execute(query, cave_context)
        elif tool_name == "run_simulation" and agent_key == "flywire":
            simulation_context = dict(context)
            simulation_context["simulation"] = args
            return agent.execute(query, simulation_context)
        elif tool_name == "visualize_neuron" and agent_key == "flywire":
            nid = args.get("neuron_id", "")
            root_ids = args.get("root_ids") or ([nid] if nid else [])
            visualization_context = dict(context)
            visualization_context["visualization"] = {**args, "root_ids": root_ids}
            mode = args.get("mode", "mesh")
            enhanced_query = f"3D {mode} {' '.join(map(str, root_ids))}" if root_ids else query
            return agent.execute(enhanced_query, visualization_context)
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
            context = dict(context or {})
            if mysql_table:
                context["mysql_table"] = mysql_table  # "new" / "old"
            provided_history = [
                message for message in context.get("history_messages", [])
                if isinstance(message, dict)
                and message.get("role") in {"user", "assistant", "system"}
                and isinstance(message.get("content"), str)
            ][-12:]
            context["history_messages"] = provided_history
            query = self._resolve_followup_query(query, context)
            try:
                history = self.memory_store.query(query, k=3)
                if history:
                    context["history_messages"].extend([
                        {"role": "system", "content": f"[相关历史对话]\n{h}"}
                        for h in history
                    ])
                context["session_id"] = session_id
            except Exception as e:
                logger.warning(f"记忆加载失败（不影响主流程）: {e}")

            # ── 注入数据源提示 ──
            if source and source != "auto":
                source_hints = {
                    "mysql": " 【使用本地 MySQL 数据库查询】",
                    "cave": " 【通过 FlyWire CAVE API 实时查询】",
                    "simulation": " 【生成 Brian2 仿真】",
                    "viz3d": " 【3D 可视化】",
                }
                hint = source_hints.get(source, "")
                if hint:
                    query = f"{query}{hint}"
                context["preferred_source"] = source
                logger.info(f"  [数据源] → {source}")

            # ── 直接路由（优先于多步调用）────────────────────
            # 检测明确的意图，跳过 LLM 多步循环直接分派
            direct_result = self._try_direct_route(query, context, session_id, source)
            if direct_result is not None:
                logger.info(f"  → 直接路由成功，跳过多步调用")
                result = direct_result
            else:
                # ── 多步工具调用 ────────────────────────────────
                logger.info(f"  → 进入多步工具调用")
                result = self._process_with_multi_step(query, context, session_id)

            # ── 保存对话记忆 ────────────────────────────────────
            if result:
                try:
                    response_text = result.get("response", "")
                    if response_text and query.strip():
                        self.memory_store.save(query, response_text)
                except Exception as e:
                    logger.warning(f"记忆保存失败（不影响主流程）: {e}")

                result["session_id"] = session_id
                result["timestamp"] = __import__('time').time()
                result["status"] = result.get("status", "success" if result.get("success") else "error")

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
