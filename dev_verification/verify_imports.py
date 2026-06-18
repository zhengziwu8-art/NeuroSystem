"""Quick import checks for core modules."""
from importlib import import_module
from typing import List

MODULES = [
    "src.llm.client",
    "src.services.sql_executor",
    "src.services.simulation_runner",
    "src.agents.neuroscience_agent",
    "src.agents.coordinator",
    "src.retrieval.memory_store",
]


def run() -> List[str]:
    results = []
    for mod in MODULES:
        try:
            import_module(mod)
            results.append(f"OK: {mod}")
        except Exception as e:
            results.append(f"FAIL: {mod} -> {e}")
    return results


if __name__ == "__main__":
    for r in run():
        print(r)
