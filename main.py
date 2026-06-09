"""应用主入口"""
import sys
import argparse
from pathlib import Path

# 添加src路径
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



def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="神经科学 LLM Agent 系统"
    )
    
    parser.add_argument(
        "command",
        choices=["api", "ui", "test", "all"],
        help="运行命令"
    )
    
    parser.add_argument(
        "--api-host",
        default=settings.API_HOST,
        help="API服务器主机"
    )
    
    parser.add_argument(
        "--api-port",
        type=int,
        default=settings.API_PORT,
        help="API服务器端口"
    )
    
    parser.add_argument(
        "--ui-port",
        type=int,
        default=settings.FRONTEND_PORT,
        help="UI端口"
    )
    
    args = parser.parse_args()
    
    logger.info(f"启动 {args.command} 模式...")
    
    try:
        if args.command == "api":
            run_api_server()
        elif args.command == "ui":
            run_streamlit_ui()
        elif args.command == "all":
            logger.info("启动完整系统...")
            logger.info("1. 启动API服务器...")
            # 在实际应用中，应该使用multiprocessing或docker来同时运行
            logger.info("请在另一个终端运行: python main.py api")
            logger.info("然后运行: python main.py ui")
    
    except KeyboardInterrupt:
        logger.info("应用已停止")
    except Exception as e:
        logger.error(f"应用错误: {e}")
        raise


if __name__ == "__main__":
    main()
