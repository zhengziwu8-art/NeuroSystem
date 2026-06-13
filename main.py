"""
[🔴 核心] 应用主入口
重要性: ⭐⭐⭐ (唯一启动点)
调用链: main.py → [api/ui/analyze/index] 子命令
子命令: api→uvicorn→FastAPI, ui→streamlit, analyze→AnalysisAgent, index→CodeRetriever
功能: CLI 入口，支持 api / ui / analyze / index 四种模式
"""
import sys
import argparse
from pathlib import Path

# Windows GBK 终端兼容
if sys.stdout.encoding and "gbk" in sys.stdout.encoding.lower():
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.utils.logger import logger
from src.utils.config import settings


def run_api_server():
    """运行API服务器"""
    logger.info("启动API服务器...")
    from src.llm.api import app
    import uvicorn
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,
        log_level=settings.LOG_LEVEL.lower()
    )


def run_streamlit_ui():
    """运行Streamlit UI"""
    logger.info("启动Streamlit UI...")
    import subprocess
    subprocess.run(
        ["streamlit", "run", "ui/app.py", "--logger.level=info"],
        cwd=Path(__file__).parent
    )


def run_analyze():
    """运行项目架构分析"""
    logger.info("运行项目架构分析...")
    from src.agents.analysis_agent import AnalysisAgent
    agent = AnalysisAgent(project_root=Path(__file__).parent)
    result = agent.execute("analyze")
    print(result.get("response", "分析完成"))
    if result.get("data") and result["data"].get("cached"):
        logger.info("(结果来自缓存)")


def run_reindex():
    """重建代码索引"""
    logger.info("重建代码索引...")
    from src.retrieval.retriever import CodeRetriever
    retriever = CodeRetriever(project_root=Path(__file__).parent)
    retriever.ensure_indexed(force_rebuild=True)
    logger.info(f"索引重建完成，共 {retriever.chunk_count} 个代码块")


def main():
    parser = argparse.ArgumentParser(
        description="神经科学 LLM Agent 系统 (v2)"
    )
    parser.add_argument(
        "command",
        choices=["api", "ui", "analyze", "index", "all"],
        help="运行命令: api=启动后端, ui=启动前端, analyze=架构分析, index=重建代码索引"
    )
    parser.add_argument(
        "--api-host", default=settings.API_HOST, help="API服务器主机"
    )
    parser.add_argument(
        "--api-port", type=int, default=settings.API_PORT, help="API服务器端口"
    )
    parser.add_argument(
        "--ui-port", type=int, default=settings.FRONTEND_PORT, help="UI端口"
    )

    args = parser.parse_args()
    logger.info(f"启动 {args.command} 模式...")

    try:
        if args.command == "api":
            run_api_server()
        elif args.command == "ui":
            run_streamlit_ui()
        elif args.command == "analyze":
            run_analyze()
        elif args.command == "index":
            run_reindex()
        elif args.command == "all":
            logger.info("请在另一个终端运行: python main.py api")
            logger.info("然后运行: python main.py ui")

    except KeyboardInterrupt:
        logger.info("应用已停止")
    except Exception as e:
        logger.error(f"应用错误: {e}")
        raise


if __name__ == "__main__":
    main()
