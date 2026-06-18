"""Basic checks for Coordinator routing and agent loading."""
from src.agents.coordinator import Coordinator


def run():
    c = Coordinator()
    print("Coordinator initialized")
    status = c.get_agent_status()
    print("Agents:", status)

    # Run a dry routing (will fallback to chat if LLM not configured)
    res = c.process_query("How many connections in the connection table?", session_id="dev")
    print("process_query returned:", res.get("status"))


if __name__ == "__main__":
    run()
