"""
[🟡 扩展] 仿真运行器 — 执行生成的 Brian2 代码并返回结果
重要性: ⭐⭐ (核心链路必需)
调用方: FlyWireAgent / 独立工具
功能: 写入临时文件 → exec 执行 Brian2 仿真 → 捕获输出
"""
import subprocess
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

from ..utils.config import settings
from ..utils.logger import logger


class SimulationRunner:
    """执行 Brian2 仿真脚本并返回结果（子进程执行，避免线程信号问题）"""

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir or settings.OUTPUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(self, code: str, filename: Optional[str] = None) -> Dict[str, Any]:
        """在子进程中执行仿真代码，捕获 stdout/stderr"""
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

        # 在子进程中执行（避免 Brian2 的 signal 只能在主线程的问题）
        # 设置 cwd 为 output_dir，让 simulation_result.png 输出到该目录
        try:
            result = subprocess.run(
                [sys.executable, str(filepath)],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=self.output_dir,  # ← 让 PNG 保存到 output_dir
            )
            stdout = result.stdout
            stderr = result.stderr
            # 查找仿真结果图片
            png_path = self.output_dir / "simulation_result.png"
            png_exists = png_path.exists()
            if result.returncode == 0:
                ret = {
                    "success": True,
                    "stdout": stdout,
                    "stderr": stderr,
                    "returncode": 0,
                    "filepath": str(filepath.absolute()),
                }
                if png_exists:
                    ret["png_path"] = str(png_path.absolute())
                return ret
            else:
                ret = {
                    "success": False,
                    "error": f"仿真退出码 {result.returncode}",
                    "stdout": stdout,
                    "stderr": stderr,
                    "returncode": result.returncode,
                    "filepath": str(filepath.absolute()),
                }
                if png_exists:
                    ret["png_path"] = str(png_path.absolute())
                return ret
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "仿真执行超时（>60秒）",
                "stdout": "",
                "stderr": "timeout",
                "returncode": -1,
                "filepath": str(filepath.absolute()),
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "traceback": __import__('traceback').format_exc(),
                "stdout": "",
                "stderr": str(e),
                "filepath": str(filepath.absolute()),
            }


# 全局单例
_runner: Optional[SimulationRunner] = None


def get_simulation_runner() -> SimulationRunner:
    global _runner
    if _runner is None:
        _runner = SimulationRunner()
    return _runner
