"""
[verify_memory_store.py] 记忆存储（Chroma）基本功能验证

功能:
  创建临时 Chroma 集合，执行一次 save → query 流程，验证记忆存储的
  写入和语义检索能力。

输入:
  无（使用临时目录 ./dev_chroma_test 避免污染生产数据）

输出:
  成功: MemoryStore saved and queried, results_count= 1
  失败: MemoryStore test failed: <错误信息>

依赖:
  - chromadb 包
  - sentence-transformers（或 Chroma 配置的 embedding 模型）

典型失败原因:
  - chromadb 未安装
  - 磁盘写入权限不足
  - embedding 模型下载失败
"""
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
