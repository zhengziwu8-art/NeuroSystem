"""
[verify_imports.py] 模块导入完整性检查

功能:
  逐一尝试导入项目核心模块，确保 import 链路畅通、依赖包已安装。

输入:
  无（内部维护 MODULES 列表）

输出:
  每行一个模块的导入结果:
    OK:   src.llm.client          → 导入成功
    FAIL: src.xxx.xxx -> 错误信息  → 导入失败及原因

依赖:
  所有被检查的模块及其传递依赖

典型失败原因:
  - 缺少第三方包（openai / pymysql / chromadb 等）
  - 语法错误或循环导入
  - 环境变量未配置导致模块内报错
"""
from importlib import import_module
from pathlib import Path
import sys
from typing import List

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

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
    results = run()
    for r in results:
        print(r)
    raise SystemExit(1 if any(result.startswith("FAIL:") for result in results) else 0)
