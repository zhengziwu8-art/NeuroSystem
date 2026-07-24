"""
测试 MemoryStore（使用临时 Chroma 目录）
"""
import pytest
import tempfile
from pathlib import Path
from src.retrieval.memory_store import MemoryStore


@pytest.fixture
def mem_store():
    """每个测试使用独立的临时 Chroma 目录"""
    with tempfile.TemporaryDirectory() as tmpdir:
        store = MemoryStore(chroma_persist_dir=tmpdir)
        try:
            yield store
        finally:
            store.close()


def test_save_and_count(mem_store):
    mem_store.save("hello", "world")
    assert mem_store.count == 1


def test_save_multiple(mem_store):
    mem_store.save("q1", "a1")
    mem_store.save("q2", "a2")
    mem_store.save("q3", "a3")
    assert mem_store.count == 3


def test_query_empty_store(mem_store):
    results = mem_store.query("anything")
    assert results == []


def test_query_returns_results(mem_store):
    mem_store.save("什么是突触可塑性？", "突触可塑性是指突触连接强度可调节的特性。")
    mem_store.save("什么是 LTP？", "长时程增强（LTP）是突触可塑性的一种形式。")
    results = mem_store.query("突触可塑性")
    assert len(results) >= 1
    assert "突触可塑性" in results[0]


def test_query_top_k(mem_store):
    mem_store.save("q1", "a1")
    mem_store.save("q2", "a2")
    mem_store.save("q3", "a3")
    mem_store.save("q4", "a4")
    mem_store.save("q5", "a5")
    results = mem_store.query("test", k=2)
    assert len(results) <= 2
