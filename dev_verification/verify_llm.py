"""Verify LLM client initialization and basic call shape (no external network)."""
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
