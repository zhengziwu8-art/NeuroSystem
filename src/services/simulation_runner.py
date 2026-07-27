"""
[🟡 扩展] 仿真运行器 — 执行生成的 Brian2 代码并返回结果
重要性: ⭐⭐ (核心链路必需)
调用方: FlyWireAgent / 独立工具
功能: 写入临时文件 → exec 执行 Brian2 仿真 → 捕获输出
"""
import subprocess
import sys
import os
from pathlib import Path
from datetime import datetime, timezone
from time import perf_counter
from typing import Dict, Any, Optional

from ..utils.config import settings
from ..utils.logger import logger


class SimulationRunner:
    """执行 Brian2 仿真脚本并返回结果（子进程执行，避免线程信号问题）"""

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir or settings.OUTPUT_DIR).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(
        self,
        code: str,
        filename: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        """在子进程中执行仿真代码，捕获 stdout/stderr"""
        if not isinstance(code, str) or not code.strip():
            return {"success": False, "error": "仿真代码不能为空", "returncode": -1}

        token = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        if not filename:
            filename = f"simulation_{token}.py"
        filename = Path(filename).name
        if not filename.lower().endswith(".py"):
            filename += ".py"

        filepath = (self.output_dir / filename).resolve()
        png_path = (self.output_dir / f"{filepath.stem}_result.png").resolve()
        timeout = float(
            timeout_seconds
            if timeout_seconds is not None
            else getattr(settings, "SIMULATION_TIMEOUT_SECONDS", 120)
        )
        if timeout <= 0:
            return {
                "success": False,
                "error": "timeout_seconds 必须大于 0",
                "returncode": -1,
                "filepath": str(filepath),
            }
        before_pngs = {
            path.resolve(): (path.stat().st_mtime_ns, path.stat().st_size)
            for path in self.output_dir.glob("*.png")
            if path.is_file()
        }

        # 写入文件
        try:
            filepath.write_text(code, encoding="utf-8")
            logger.info(f"仿真代码已写入: {filepath}")
        except Exception as e:
            return {"success": False, "error": f"写入文件失败: {e}"}

        # 在子进程中执行（避免 Brian2 的 signal 只能在主线程的问题）
        # 设置 cwd 为 output_dir，让 simulation_result.png 输出到该目录
        try:
            env = os.environ.copy()
            env["NEURO_SIMULATION_PNG"] = png_path.name
            started = perf_counter()
            result = subprocess.run(
                [sys.executable, str(filepath)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                cwd=str(self.output_dir),
                env=env,
            )
            elapsed = perf_counter() - started
            stdout = result.stdout
            stderr = result.stderr
            changed_pngs = []
            for candidate in self.output_dir.glob("*.png"):
                resolved = candidate.resolve()
                state = (candidate.stat().st_mtime_ns, candidate.stat().st_size)
                if before_pngs.get(resolved) != state:
                    changed_pngs.append(resolved)
            actual_png = png_path if png_path in changed_pngs else (
                max(changed_pngs, key=lambda path: path.stat().st_mtime_ns)
                if changed_pngs else None
            )
            common = {
                "stdout": stdout,
                "stderr": stderr,
                "returncode": result.returncode,
                "filepath": str(filepath),
                "duration_seconds": round(elapsed, 3),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            if actual_png is not None:
                common["png_path"] = str(actual_png)
            if result.returncode == 0:
                return {"success": True, **common}
            return {
                "success": False,
                "error": f"仿真退出码 {result.returncode}",
                **common,
            }
        except subprocess.TimeoutExpired as exc:
            return {
                "success": False,
                "error": f"仿真执行超时（>{timeout:g}秒）",
                "stdout": (exc.stdout or "") if isinstance(exc.stdout, str) else "",
                "stderr": (exc.stderr or "") if isinstance(exc.stderr, str) else "timeout",
                "returncode": -1,
                "filepath": str(filepath),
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
