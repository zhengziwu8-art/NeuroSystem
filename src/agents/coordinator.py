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
        return """你是一位果蝇神经科学 AI 助手。你可以分步使用工具来回答用户的问题。

关键规则：
1. 尽可能用最少的步骤完成任务（通常 1-3 步即可）
2. 每一步可以调用 1 个或多个工具来并行执行
3. 一旦收集到足够的信息，立即给出最终回答——不要再调用额外工具
4. 工具返回的结果已经包含了你需要的所有数据，直接使用它们来回答
5. 不要在同一个工具上反复调用——如果某工具已经返回了有用的数据，就用这些数据回答
6. 最多可以执行 8 步，但请尽量在 3 步内完成
7. 如果工具返回了错误，告诉我错误内容即可，不要反复重试同一个工具
"""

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
                    "session_id": session_id,
                    "agent_used": "multi_step",
                }

            # 先把 LLM 的回复（含 tool_calls）加入消息列表
            messages.append(msg)

            # 执行 LLM 选择的每个工具
            for tc in msg.tool_calls:
                tool_name = tc.function.name
                import json
                args = json.loads(tc.function.arguments)
                logger.info(f"    执行工具: {tool_name}, 参数: {args}")
                called_tools_history.append(tool_name)

                agent_key = _TOOL_TO_AGENT.get(tool_name, "chat")
                agent = self._get_agent(agent_key)

                result = self._run_agent_once(agent, tool_name, query, context, args)

                # 将工具执行结果喂回给 LLM
                result_content = result.get("response", str(result))
                # 去除容易导致编码问题的特殊字符（emoji等）
                result_clean = result_content.replace('🟢', '[绿]').replace('🔴', '[红]').replace('🟡', '[黄]')
                result_clean = result_clean.replace('✅', '[是]').replace('❌', '[否]').replace('⏹', '[停]')
                result_clean = result_clean.replace('📊', '[图]').replace('📁', '[夹]').replace('🧬', '[DNA]')
                result_clean = result_clean.replace('💬', '[聊]').replace('⚙️', '[设]').replace('🔹', '*')
                result_clean = result_clean.replace('●', '*').replace('○', '*')
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": str(result_clean)[:2000],  # 截断防止超长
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
        elif tool_name == "run_simulation" and agent_key == "flywire":
            nid = args.get("neuron_id", "")
            model_type = args.get("model_type", "lif")
            parts = ["仿真"]
            if nid:
                parts.append(str(nid))
            elif args.get("neuron_count"):
                parts.append(f"{args['neuron_count']}个神经元")
            parts.append(f"模型 {model_type}")
            if args.get("duration_ms") is not None:
                parts.append(f"{args['duration_ms']}ms")
            if args.get("input_current") is not None:
                parts.append(f"输入电流 {args['input_current']}pA")
            enhanced_query = " ".join(parts) if len(parts) > 2 else query
            return agent.execute(enhanced_query, context)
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

        # ── 仿真关键词 → 直接路由到 FlyWireAgent ────────────
        sim_keywords = ["仿真", "模拟", "lif", "izhikevich", "adex", "brian2",
                       "spiking", "发放", "神经元模型", "run simulation"]
        if any(kw in q for kw in sim_keywords):
            logger.info(f"  [直接路由] 检测到仿真意图")
            agent = self._get_agent("flywire")
            result = agent.execute(query, context)
            if result.get("success", True):
                return {
                    "status": "success",
                    "response": result.get("response", ""),
                    "session_id": session_id,
                    "agent_used": "flywire_simulation",
                }

        # ── 3D/可视化关键词 → 直接路由到 FlyWireAgent ───────
        viz_keywords = ["3d", "可视化", "visualize", "neuroglancer", "三维",
                       "形态", "skeleton", "mesh"]
        if any(kw in q for kw in viz_keywords):
            logger.info(f"  [直接路由] 检测到可视化意图")
            agent = self._get_agent("flywire")
            result = agent.execute(query, context)
            if result.get("success", True):
                return {
                    "status": "success",
                    "response": result.get("response", ""),
                    "session_id": session_id,
                    "agent_used": "flywire_viz",
                }

        # ── SQL/数据库查询关键词 → 直接路由到 NeuroscienceAgent ──
        sql_keywords = ["表", "记录", "条", "count", "统计", "数量", "多少",
                       "连接", "突触", "神经元", "gaba", "ach", "glut",
                       "脑区", "半脑", "类型", "神经递质", "nt_type",
                       "pre_pt", "post_pt", "root_id"]
        sql_intent_count = sum(1 for kw in sql_keywords if kw in q)
        explicitly_cave = source == "cave" or "cave" in q or "flywire" in q
        if (sql_intent_count >= 2 and not explicitly_cave) or source == "mysql":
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
        cave_keywords = ["cave", "flywire", "神经元信息", "上游", "下游",
                        "突触前", "突触后", "伙伴", "连接组",
                        "7205759406", "root id"]
        if any(kw in q for kw in cave_keywords):
            logger.info(f"  [直接路由] 检测到 CAVE/FlyWire 查询")
            agent = self._get_agent("flywire")
            result = agent.execute(query, context)
            if result.get("success", True):
                return {
                    "status": "success",
                    "response": result.get("response", ""),
                    "session_id": session_id,
                    "agent_used": "flywire_cave",
                }

        # ── 常识/概念问答 → 直接路由到 ChatAgent ────────────
        chat_keywords = ["什么是", "解释", "介绍", "概念", "定义", "含义",
                        "what", "what is", "explain", "describe",
                        "你好", "hello", "hi", "help", "帮助","能力","可以做什么"]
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
