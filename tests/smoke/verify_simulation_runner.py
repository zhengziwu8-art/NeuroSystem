"""
[verify_simulation_runner.py] 仿真运行器基本功能验证

功能:
  验证 SimulationRunner 能否正常写入 Python 脚本文件，并在隔离命名空间中
  执行代码、捕获 stdout/stderr。**不依赖 Brian2 库**，仅验证 exec 框架本身。

输入:
  无（内部构造一个简单的 print 语句作为测试代码）

输出:
  - SimulationRunner instance: True / False
  - run success: True（执行成功）
  - stdout: hello_sim（捕获到的标准输出）

依赖:
  - src.utils.config.settings.OUTPUT_DIR（输出目录需可写）

典型失败原因:
  - 输出目录不可写
  - exec 执行环境异常
"""
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.services.simulation_runner import SimulationRunner, get_simulation_runner


def run():
    runner = get_simulation_runner()
    print("SimulationRunner instance:", isinstance(runner, SimulationRunner))

    code = "print('hello_sim')\n"
    res = runner.run(code, filename="dev_test_sim.py")
    print("run success:", res.get("success"))
    if not res.get("success"):
        print("error:", res.get("error"))
    else:
        print("stdout:", res.get("stdout"))
    return bool(res.get("success"))


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
