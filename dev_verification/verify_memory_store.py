"""Verify MemoryStore basic operations (creates collection, add/query) using local Chroma if available."""
from src.retrieval.memory_store import MemoryStore


def run():
    try:
        store = MemoryStore(chroma_persist_dir="./dev_chroma_test")
        store.save("test query", "test response")
        q = store.query("test")
        print("MemoryStore saved and queried, results_count=", len(q))
    except Exception as e:
        print("MemoryStore test failed:", e)


if __name__ == "__main__":
    run()
