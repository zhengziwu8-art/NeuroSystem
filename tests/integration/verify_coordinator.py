"""
[verify_coordinator.py] 协调器（Coordinator）集成验证（真实 API）

功能:
  验证 Coordinator 的完整执行链路：
  初始化 → Function Calling 意图识别 → Agent 路由 → 自省循环 → 返回结果。
  **会实际调用 DeepSeek API 和 MySQL 数据库。**

与 tests/test_coordinator.py 的区别:
  - 本脚本: 真实 API 调用，验证"真实环境下能否跑通"
  - tests/test_coordinator.py (同级): 全部使用 mock，验证"逻辑是否正确"
  - 两者互补，如果本脚本失败但 pytest 通过，说明是环境/配置问题
  - 如果 pytest 失败但本脚本通过，说明是 mock 与真实行为不一致

输入:
  无（内部构造一条查询 "How many connections in the connection table?"）

输出:
  - Coordinator initialized（初始化成功）
  - Agents: {...}（各 Agent 状态）
  - process_query returned: success（全链路通畅）

依赖:
  - DeepSeek API（需要有效的 DEEPSEEK_API_KEY）
  - MySQL 数据库
  - 所有 Agent 模块（NeuroscienceAgent / FlyWireAgent / AnalysisAgent / ChatAgent）
  - Chroma 记忆存储

典型失败原因:
  - API 密钥无效或网络不通
  - 数据库连接失败
  - 某个 Agent 模块导入或执行异常
  - 记忆存储 Chroma 初始化失败
"""
import sys
from pathlib import Path

# Ensure project root is on sys.path so `src` can be imported
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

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
