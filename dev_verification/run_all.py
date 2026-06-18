"""Run all verification scripts and summarize results."""
import sys
from pathlib import Path
import importlib
import traceback

# Ensure project root is on sys.path so `dev_verification` can be imported
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

SCRIPTS = [
    "dev_verification.verify_imports",
    "dev_verification.verify_llm",
    "dev_verification.verify_sql_executor",
    "dev_verification.verify_memory_store",
    "dev_verification.verify_simulation_runner",
    "dev_verification.verify_neuroscience_agent",
    "dev_verification.verify_coordinator",
]


def run():
    summary = []
    for mod in SCRIPTS:
        print(f"--- Running {mod} ---")
        try:
            m = importlib.import_module(mod)
            if hasattr(m, "run"):
                try:
                    m.run()
                    summary.append((mod, "OK"))
                except Exception as e:
                    print(traceback.format_exc())
                    summary.append((mod, f"FAIL: {e}"))
            else:
                summary.append((mod, "NO_RUN"))
        except Exception as e:
            print(traceback.format_exc())
            summary.append((mod, f"IMPORT_FAIL: {e}"))

    print("\nSummary:")
    for mod, status in summary:
        print(mod, status)


if __name__ == "__main__":
    run()
