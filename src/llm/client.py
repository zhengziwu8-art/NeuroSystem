"""
[🔴 核心] LLMClient — DeepSeek API 客户端封装
重要性: ⭐⭐⭐ (所有 LLM 调用的唯一出口)
调用方: NeuroscienceAgent, ChatAgent, api.py
调用链: Agent → LLMClient.chat() → OpenAI SDK → DeepSeek API
功能: 封装 OpenAI 兼容接口，支持单轮生成、多轮对话、带 RAG 上下文的多轮对话
"""
from typing import Optional, Dict, Any
from openai import OpenAI
from ..utils.config import settings
from ..utils.logger import logger
from ..utils.retry import retry


class LLMClient:
    """LLM客户端包装 - 支持DeepSeek API
    
    DeepSeek API与OpenAI API兼容，使用OpenAI客户端即可
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = None,
        max_tokens: int = None,
        timeout: Optional[float] = None,
    ):
        """初始化LLM客户端
        
        Args:
            api_key: API密钥，默认使用DeepSeek密钥
            model: 模型名称，默认使用 deepseek-v4-flash
            base_url: API基础URL，默认使用DeepSeek
            temperature: 温度参数
            max_tokens: 最大token数
            timeout: API 请求超时秒数，None=不限时
        """
        self.api_key = api_key or settings.DEEPSEEK_API_KEY
        self.model = model or settings.LLM_MODEL
        self.base_url = base_url or settings.DEEPSEEK_BASE_URL
        self.temperature = temperature if temperature is not None else settings.TEMPERATURE
        self.max_tokens = max_tokens or settings.MAX_TOKENS
        self.timeout = timeout
        
        if not self.api_key:
            logger.warning("未设置DeepSeek API密钥")
        
        # 构建 timeout 参数：始终使用 settings.API_QUERY_TIMEOUT 或默认 120s
        if self.timeout is None:
            if settings.ALLOW_TIMEOUT:
                self.timeout = settings.API_QUERY_TIMEOUT
            else:
                self.timeout = 120  # 即使 ALLOW_TIMEOUT=False 也设默认超时防止挂死
        client_kwargs = {"timeout": self.timeout}
        
        # DeepSeek API兼容OpenAI，使用OpenAI客户端
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            **client_kwargs
        ) if self.api_key else None
        
        logger.info(f"初始化DeepSeek LLM客户端: {self.model}")
    
    @retry(max_retries=2, base_delay=2.0, exceptions=(ConnectionError, TimeoutError))
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """生成回复"""
        if not self.client:
            logger.error("LLM客户端未初始化")
            return "错误: LLM客户端未初始化"
        
        try:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                **kwargs
            )
            result = response.choices[0].message.content
            logger.debug(f"LLM生成内容长度: {len(result)}")
            return result
        
        except Exception as e:
            logger.error(f"LLM生成失败: {e}")
            raise

    def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
    ):
        """流式生成回复（逐 token 产出）"""
        if not self.client:
            logger.error("LLM客户端未初始化")
            yield "错误: LLM客户端未初始化"
            return
        
        try:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=True,
            )
            for chunk in stream:
                if chunk.choices and len(chunk.choices) > 0:
                    delta = chunk.choices[0].delta
                    if delta and delta.content:
                        yield delta.content
        except Exception as e:
            logger.error(f"LLM流式生成失败: {e}")
            yield f"\n\n[错误: {e}]"
    
    @retry(max_retries=2, base_delay=2.0, exceptions=(ConnectionError, TimeoutError))
    def chat(
        self,
        messages,
        **kwargs
    ) -> str:
        """多轮对话
        
        Args:
            messages: 可以是消息列表 [{"role": "...", "content": "..."}]
                     或单个字符串（会自动转换为用户消息）
        """
        if not self.client:
            logger.error("LLM客户端未初始化")
            return "错误: LLM客户端未初始化"
        
        if isinstance(messages, str):
            messages = [{"role": "user", "content": messages}]
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                **kwargs
            )
            
            return response.choices[0].message.content
        
        except Exception as e:
            logger.error(f"多轮对话失败: {e}")
            raise

    def chat_with_context(
        self,
        user_query: str,
        system_context_messages: list,
        recent_history: Optional[list] = None,
        **kwargs
    ) -> str:
        messages = []
        messages.append({"role": "system", "content": settings.SYSTEM_PROMPT})
        messages.extend(system_context_messages)
        if recent_history:
            messages.extend(recent_history[-6:])
        messages.append({"role": "user", "content": user_query})
        return self.chat(messages, **kwargs)

    @retry(max_retries=2, base_delay=1.0, exceptions=(ConnectionError, TimeoutError))
    def detect_intent(
        self,
        query: str,
        tools: list,
    ) -> Dict[str, Any]:
        """使用 Function Calling 检测用户意图，返回 {tool_name, arguments}。

        Args:
            query: 用户输入
            tools: OpenAI 格式的 tools 定义列表（from definitions.py）

        Returns:
            {"name": "tool_name", "arguments": {dict}} 或 {"name": "chat", "arguments": {"message": query}}
        """
        if not self.client:
            return {"name": "chat", "arguments": {"message": query}}

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个路由助手。根据用户的问题，选择最合适的工具并返回。只返回工具调用，不要额外解释。"},
                    {"role": "user", "content": query}
                ],
                tools=tools,
                tool_choice="auto",
                temperature=0,
                max_tokens=100,
            )
            msg = response.choices[0].message
            if msg.tool_calls:
                tc = msg.tool_calls[0]
                import json
                args = json.loads(tc.function.arguments)
                return {"name": tc.function.name, "arguments": args}
            return {"name": "chat", "arguments": {"message": query}}
        except Exception as e:
            logger.warning(f"Intent detection failed, falling back to chat: {e}")
            return {"name": "chat", "arguments": {"message": query}}


    @retry(max_retries=2, base_delay=2.0, exceptions=(ConnectionError, TimeoutError))
    def chat_with_tools(
        self,
        messages: list,
        tools: Optional[list] = None,
    ):
        """发送消息给 LLM，支持多工具调用。返回原始 message 对象。

        Args:
            messages: 对话消息列表
            tools: 可选的工具定义列表

        Returns:
            OpenAI ChatCompletion message 对象，包含 .content 和 .tool_calls
        """
        if not self.client:
            return None

        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        try:
            response = self.client.chat.completions.create(**kwargs)
            return response.choices[0].message
        except Exception as e:
            logger.error(f"chat_with_tools 调用失败: {e}")
            raise


# 全局LLM客户端
_llm_client: Optional[LLMClient] = None
_llm_client_settings_version: Optional[tuple] = None


def _settings_version() -> tuple:
    """返回当前设置的关键值，用于检测变化"""
    return (settings.ALLOW_TIMEOUT, settings.API_QUERY_TIMEOUT, settings.LLM_MODEL, settings.DEEPSEEK_API_KEY, settings.TEMPERATURE, settings.MAX_TOKENS)


def get_llm_client() -> LLMClient:
    """获取全局LLM客户端（按需重建以反映设置变化）"""
    global _llm_client, _llm_client_settings_version
    current_ver = _settings_version()
    if _llm_client is None or _llm_client_settings_version != current_ver:
        _llm_client = LLMClient()
        _llm_client_settings_version = current_ver
        logger.info("LLM客户端已重建（设置变更）")
    return _llm_client


def get_langchain_llm():
    """获取 LangChain 兼容的 LLM 对象
    
    Returns:
        ChatOpenAI 或 None（如果 langchain 未安装）
    """
    try:
        from langchain_openai import ChatOpenAI
        
        llm = ChatOpenAI(
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
            model=settings.LLM_MODEL,
            temperature=settings.TEMPERATURE,
            max_tokens=settings.MAX_TOKENS
        )
        
        logger.info("创建 LangChain ChatOpenAI 客户端")
        return llm
        
    except ImportError:
        logger.warning("langchain_openai 未安装，无法创建 LangChain LLM")
        return None
    except Exception as e:
        logger.error(f"创建 LangChain LLM 失败: {e}")
        return None
