"""
[🔴 核心] 应用主入口
重要性: ⭐⭐⭐ (唯一启动点)
调用链: main.py → [api/ui/index] 子命令，无参数→一键启动全部
功能: 双模式入口 — 无参数启动全部(API后台+UI前台)，有参数执行子命令
"""
import sys
import subprocess
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

# Windows GBK 终端兼容
if sys.stdout.encoding and "gbk" in sys.stdout.encoding.lower():
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# pip install -e . 后无需 sys.path 操作

from src.utils.logger import logger
from src.utils.config import settings


# MySQL 连接由外部确保，不再自动启动


def _project_python() -> str:
    """Return the project virtual-environment interpreter when it exists."""
    candidates = (
        PROJECT_ROOT / ".venv" / "Scripts" / "python.exe",
        PROJECT_ROOT / ".venv" / "bin" / "python",
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _streamlit_command(*extra_args: str) -> list[str]:
    """Build a Streamlit command that cannot resolve to a global installation."""
    return [
        _project_python(),
        "-m",
        "streamlit",
        "run",
        str(PROJECT_ROOT / "ui" / "app.py"),
        *extra_args,
    ]


def run_api_server():
    from src.llm.api import app
    import uvicorn
    uvicorn.run(app, host=settings.API_HOST, port=settings.API_PORT,
                reload=False, log_level=settings.LOG_LEVEL.lower())


def run_streamlit_ui():
    subprocess.run(
        _streamlit_command("--logger.level=info"),
        cwd=PROJECT_ROOT,
        check=False,
    )


def run_reindex():
    from src.retrieval.retriever import CodeRetriever
    r = CodeRetriever(project_root=Path(__file__).parent)
    r.ensure_indexed(force_rebuild=True)
    logger.info(f"索引重建完成，共 {r.chunk_count} 个代码块")


def run_all():
    """一键启动全部，日志全部显示在当前终端"""
    python = _project_python()
    root = PROJECT_ROOT

    # MySQL 连接由外部确保，不再自动启动

    # API 后台启动，stdout=None 表示继承当前终端输出
    logger.info("启动 API 后端...")
    api = subprocess.Popen([python, "-m", "src.llm.api"], cwd=root)
    time.sleep(3)

    # UI 前台启动（Ctrl+C 会传到这里）
    logger.info("启动 Streamlit 前端...")
    try:
        subprocess.run(_streamlit_command(), cwd=root, check=False)
    except KeyboardInterrupt:
        logger.info("正在关闭...")
    finally:
        api.terminate()
        api.wait(timeout=10)
        logger.info("NeuroSystem 已关闭")


if __name__ == "__main__":
    # 无参数 → 一键启动；有参数 → 原行为
    if len(sys.argv) == 1:
        run_all()
    else:
        cmd = sys.argv[1]
        if cmd == "api":
            run_api_server()
        elif cmd == "ui":
            run_streamlit_ui()
        elif cmd == "index":
            run_reindex()
        elif cmd == "db":
            print("请手动碮认 MySQL 连接")
            print("可使用: mysql -u root -p -e 'SELECT 1' 测试")
        else:
            print(f"未知命令: {cmd}，可用命令: api / ui / index / db")
