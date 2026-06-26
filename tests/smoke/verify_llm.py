"""
[verify_llm.py] LLM 客户端基础验证

功能:
  验证 LLMClient 能否正常实例化，以及核心方法（generate / chat / detect_intent）
  是否存在。**不发送任何网络请求**，仅做本地对象结构检查。

输入:
  无（自动从 settings 读取 API Key 等配置）

输出:
  - LLM client instance: True / False
  - methods: generate=True, chat=True, detect_intent=True

依赖:
  - openai 包
  - src.utils.config.settings（需要 DEEPSEEK_API_KEY，缺失时仍可实例化但会警告）

典型失败原因:
  - openai 未安装
  - 环境变量读取失败
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.llm.client import LLMClient, get_llm_client


def run():
    client = get_llm_client()
    ok = isinstance(client, LLMClient)
    print("LLM client instance:", ok)
    # Check methods exist
    has_generate = hasattr(client, "generate")
    has_chat = hasattr(client, "chat")
    has_detect = hasattr(client, "detect_intent")
    print("methods: generate={}, chat={}, detect_intent={}".format(has_generate, has_chat, has_detect))


if __name__ == "__main__":
    run()
