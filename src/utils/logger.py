"""
[🟢 工具] 日志配置
重要性: ⭐ (辅助)
调用方: 几乎所有模块
功能: 配置日志格式、文件输出、控制台输出
"""
import logging
import logging.handlers
from pathlib import Path
from .config import settings


def setup_logger(name: str = None) -> logging.Logger:
    """配置日志"""
    if name is None:
        name = settings.APP_NAME
    
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, settings.LOG_LEVEL))
    
    # 创建日志目录
    log_dir = Path(settings.LOG_FILE).parent
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # 文件处理器
    file_handler = logging.handlers.RotatingFileHandler(
        settings.LOG_FILE,
        maxBytes=10_000_000,  # 10MB
        backupCount=5
    )
    
    # 控制台处理器（修复 Windows GBK 编码问题）
    import sys
    console_handler = logging.StreamHandler(sys.stderr)
    if hasattr(sys.stderr, 'encoding') and sys.stderr.encoding and sys.stderr.encoding.upper() in ('GBK', 'GB2312', 'CP936'):
        # 对 GBK 编码环境，将非 ASCII 字符替换为 '?'
        class GbkStreamHandler(logging.StreamHandler):
            def emit(self, record):
                try:
                    msg = self.format(record)
                    stream = self.stream
                    # 先尝试正常写入，若编码失败则替换不可编码字符
                    try:
                        stream.write(msg + self.terminator)
                    except UnicodeEncodeError:
                        encoded = msg.encode(stream.encoding, errors='replace').decode(stream.encoding)
                        stream.write(encoded + self.terminator)
                    self.flush()
                except RecursionError:
                    raise
                except Exception:
                    self.handleError(record)
        console_handler = GbkStreamHandler(sys.stderr)
    
    # 日志格式
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


logger = setup_logger()
