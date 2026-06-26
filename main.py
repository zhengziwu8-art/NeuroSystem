"""
[🔴 核心] 应用主入口
重要性: ⭐⭐⭐ (唯一启动点)
调用链: main.py → [api/ui/analyze/index] 子命令，无参数→一键启动全部
功能: 双模式入口 — 无参数启动全部(API后台+UI前台)，有参数执行子命令
"""
import sys
import subprocess
import time
from pathlib import Path

# Windows GBK 终端兼容
if sys.stdout.encoding and "gbk" in sys.stdout.encoding.lower():
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.utils.logger import logger
from src.utils.config import settings


def ensure_mysql():
    """检查 MySQL 是否运行，若未运行则自动启动。

    适用于 Windows 环境，MySQL 安装在 E:\MySQL\mysql-8.0.23-winx64。
    启动后自动用 root/root123 尝试连接验证。
    """
    import pymysql

    def try_connect() -> bool:
        try:
            conn = pymysql.connect(
                host=settings.DB_HOST or "localhost",
                port=settings.DB_PORT or 3306,
                user=settings.DB_USER or "root",
                password=settings.DB_PASSWORD or "root123",
                database=settings.DB_NAME or "flywire",
                connect_timeout=3,
            )
            conn.close()
            return True
        except Exception:
            return False

    if try_connect():
        logger.info("MySQL 已运行，无需启动")
        return True

    logger.info("MySQL 未运行，正在启动...")
    mysql_bin = r"E:\MySQL\mysql-8.0.23-winx64\bin"
    try:
        # 启动 MySQL 服务
        subprocess.run(
            ["net", "start", "mysql"],
            cwd=mysql_bin,
            capture_output=True,
            text=True,
            timeout=15,
        )
        # 等待服务就绪
        for _ in range(10):
            if try_connect():
                logger.info("MySQL 启动成功")
                return True
            time.sleep(1)
        logger.error("MySQL 启动后无法连接")
        return False
    except FileNotFoundError:
        logger.error(f"未找到 MySQL 目录: {mysql_bin}")
        return False
    except subprocess.TimeoutExpired:
        logger.error("MySQL 启动超时")
        return False
    except Exception as e:
        logger.error(f"MySQL 启动失败: {e}")
        return False


def run_api_server():
    from src.llm.api import app
    import uvicorn
    uvicorn.run(app, host=settings.API_HOST, port=settings.API_PORT,
                reload=False, log_level=settings.LOG_LEVEL.lower())


def run_streamlit_ui():
    subprocess.run(["streamlit", "run", "ui/app.py", "--logger.level=info"],
                   cwd=Path(__file__).parent)


def run_analyze():
    from src.agents.analysis_agent import AnalysisAgent
    agent = AnalysisAgent(project_root=Path(__file__).parent)
    result = agent.execute("analyze")
    print(result.get("response", "分析完成"))


def run_reindex():
    from src.retrieval.retriever import CodeRetriever
    r = CodeRetriever(project_root=Path(__file__).parent)
    r.ensure_indexed(force_rebuild=True)
    logger.info(f"索引重建完成，共 {r.chunk_count} 个代码块")


def run_all():
    """一键启动全部，日志全部显示在当前终端"""
    python = sys.executable
    root = Path(__file__).parent

    ensure_mysql()

    # API 后台启动，stdout=None 表示继承当前终端输出
    logger.info("启动 API 后端...")
    api = subprocess.Popen([python, "-m", "src.llm.api"], cwd=root)
    time.sleep(3)

    # UI 前台启动（Ctrl+C 会传到这里）
    logger.info("启动 Streamlit 前端...")
    try:
        subprocess.run(["streamlit", "run", "ui/app.py"], cwd=root)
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
        elif cmd == "analyze":
            ensure_mysql()
            run_analyze()
        elif cmd == "index":
            run_reindex()
        elif cmd == "db":
            ensure_mysql()
        else:
            print(f"未知命令: {cmd}，可用命令: api / ui / analyze / index / db")
