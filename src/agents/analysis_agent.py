"""
[🟡 扩展] Analysis Agent — 项目架构分析 Agent
重要性: ⭐⭐ (扩展 Agent，来自 step5 核心功能)
调用方: Coordinator (src/agents/coordinator.py), main.py (analyze 子命令)
调用链: Coordinator/AnalyzeCLI → AnalysisAgent → ProjectAnalyzer
功能: 对项目 .py 文件进行 AST 扫描，生成模块依赖图与架构分析报告
"""
from typing import Dict, Any, Optional
from pathlib import Path

from .base_agent import BaseAgent
from ..analysis.arch_analyzer import ProjectAnalyzer
from ..utils.logger import logger


class AnalysisAgent(BaseAgent):
    """Agent that generates project architecture analysis reports."""

    def __init__(self, name: str = "AnalysisAgent", project_root: Optional[Path] = None):
        super().__init__(name)
        self.project_root = project_root or Path.cwd()
        self._cached_report: Optional[str] = None
        self._cached_mtime: float = 0.0

    def execute(self, task: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Generate or retrieve the project architecture report.

        The report is cached and automatically refreshed when project files change.
        """
        logger.info("AnalysisAgent 收到架构分析请求")

        try:
            # Check latest mtime
            latest_mtime = self._get_latest_mtime()
            if self._cached_report is not None and latest_mtime <= self._cached_mtime:
                logger.info("  使用缓存的架构报告")
                return {
                    "success": True,
                    "response": self._cached_report,
                    "data": {"report": self._cached_report, "cached": True},
                }

            logger.info("  检测到文件变化，正在全量分析项目...")
            analyzer = ProjectAnalyzer(self.project_root)
            analyzer.scan()
            self._cached_report = analyzer.generate_report()
            self._cached_mtime = latest_mtime

            return {
                "success": True,
                "response": self._cached_report,
                "data": {"report": self._cached_report, "cached": False},
            }

        except Exception as e:
            logger.error(f"架构分析失败: {e}", exc_info=True)
            return {"success": False, "error": str(e), "response": f"分析失败: {e}"}

    def _get_latest_mtime(self) -> float:
        """Find the most recent modification time among .py files in the project."""
        latest = 0.0
        for py_file in self.project_root.rglob("*.py"):
            try:
                mtime = py_file.stat().st_mtime
                if mtime > latest:
                    latest = mtime
            except OSError:
                continue
        return latest
