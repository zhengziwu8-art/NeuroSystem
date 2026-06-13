"""
[🟡 扩展] 仿真运行器 — 执行生成的 Brian2 代码并返回结果
重要性: ⭐⭐ (核心链路必需)
调用方: FlyWireAgent / 独立工具
功能: 写入临时文件 → exec 执行 Brian2 仿真 → 捕获输出
"""
import sys
import io
import traceback
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

from ..utils.config import settings
from ..utils.logger import logger


class SimulationRunner:
    """执行 Brian2 仿真脚本并返回结果"""

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir or settings.OUTPUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(self, code: str, filename: Optional[str] = None) -> Dict[str, Any]:
        """在当前进程中执行仿真代码，捕获 stdout/stderr"""
        if not filename:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"simulation_{ts}.py"

        filepath = self.output_dir / filename

        # 写入文件
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(code)
            logger.info(f"仿真代码已写入: {filepath}")
        except Exception as e:
            return {"success": False, "error": f"写入文件失败: {e}"}

        # 在隔离的命名空间中 exec 执行
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()
        old_stdout, old_stderr = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = stdout_capture, stderr_capture

        try:
            exec_globals = {"__name__": "__simulation__"}
            exec(code, exec_globals)
            stdout = stdout_capture.getvalue()
            stderr = stderr_capture.getvalue()
            return {
                "success": True,
                "stdout": stdout,
                "stderr": stderr,
                "returncode": 0,
                "filepath": str(filepath.absolute()),
            }
        except Exception as e:
            tb = traceback.format_exc()
            return {
                "success": False,
                "error": str(e),
                "traceback": tb,
                "stdout": stdout_capture.getvalue(),
                "stderr": stderr_capture.getvalue(),
                "filepath": str(filepath.absolute()),
            }
        finally:
            sys.stdout, sys.stderr = old_stdout, old_stderr


# 全局单例
_runner: Optional[SimulationRunner] = None


def get_simulation_runner() -> SimulationRunner:
    global _runner
    if _runner is None:
        _runner = SimulationRunner()
    return _runner
