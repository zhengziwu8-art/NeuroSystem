"""Smoke tests for NeuroscienceAgent execute path with a harmless input.

This will not call external LLM if DeepSeek key missing — it relies on agent to handle missing client.
"""
from src.agents.neuroscience_agent import get_neuroscience_agent, NeuroscienceAgent


def run():
    agent = get_neuroscience_agent()
    print("NeuroscienceAgent instance:", isinstance(agent, NeuroscienceAgent))

    res = agent.execute("count connections where neuropil = 'CA1'", context={})
    print("execute returned success:", res.get("success"))
    print("sql:", res.get("sql"))


if __name__ == "__main__":
    run()
