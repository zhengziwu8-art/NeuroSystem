"""
[🔴 核心] 配置管理
重要性: ⭐⭐⭐ (所有模块都依赖)
调用方: 几乎所有模块
功能: 使用 pydantic-settings 管理应用配置，支持 .env 覆盖
警告: DEEPSEEK_API_KEY 和 DB_PASSWORD 必须从 .env 加载，不可硬编码
"""
import os
from pathlib import Path
from typing import Any, Dict

try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings


class Settings(BaseSettings):
    """应用配置"""
    
    # 应用信息
    APP_NAME: str = "Neuroscience LLM Agent"
    VERSION: str = "1.0.0"
    
    # LLM 配置 (DeepSeek)
    LLM_PROVIDER: str = "deepseek"
    LLM_MODEL: str = "deepseek-chat"
    DEEPSEEK_API_KEY: str = ""  # 从 .env 加载，不要硬编码
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    TEMPERATURE: float = 0.1    # 0.1的温度值，以高概率词为主，偶尔使用次优词，稳定且略有变化
    MAX_TOKENS: int = 4096
    
    # CAVEclient 配置
    CAVE_DATASTACK: str = "flywire_fafb_production"
    CAVE_TOKEN_PATH: str = os.path.expanduser("~/.cloudvolume/secrets/cave-secret.json")
    
    # 向量数据库配置
    VECTOR_DB_PATH: str = "data/vector_db"
    CHROMA_PERSIST_DIR: str = "data/chroma"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    
    # 数据库配置
    DATABASE_URL: str = "mysql+pymysql://root:@localhost:3306/flywire"  # 密码从 .env DB_PASSWORD 加载
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""  # 从 .env 加载，不要硬编码
    DB_NAME: str = "flywire"


    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/neurosystem.log"
    
    # 服务配置
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    FRONTEND_PORT: int = 8501
    
    # 仿真参数配置 - 神经元参数
    DEFAULT_TAU: float = 10.0           # 膜时间常数 (ms)
    DEFAULT_V_REST: float = -70.0       # 静息电位 (mV)
    DEFAULT_V_THRESHOLD: float = -50.0  # 阈值电位 (mV)
    DEFAULT_V_RESET: float = -65.0      # 重置电位 (mV)
    
    # 仿真参数配置 - 突触参数
    SYNAPSE_WEIGHT_SCALE: float = 0.5   # 突触权重缩放因子
    SYNAPSE_SCALING_FACTOR: float = 0.05
    SYNAPSE_SATURATION_THRESHOLD: float = 20.0
    
    # 仿真参数配置 - 运行参数
    DEFAULT_SIMULATION_DURATION: float = 100.0  # 默认仿真时长 (ms)
    DEFAULT_SIMULATION_DT: float = 0.1          # 默认时间步长 (ms)
    DEFAULT_INPUT_CURRENT: float = 20.0         # 默认输入电流 (pA)
    
    # 输出目录
    OUTPUT_DIR: str = "data/output"
    
    # 系统提示词
    SYSTEM_PROMPT: str = "你是一位神经科学和计算建模专家。请根据提供的上下文准确回答用户问题。"

    # 调试模式
    DEBUG: bool = False
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


def load_config(config_path: str = None) -> Dict[str, Any]:
    """加载 YAML 配置文件"""
    try:
        import yaml
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "configs" / "config.yaml"
        
        if not os.path.exists(config_path):
            return {}
        
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        return config or {}
    except Exception:
        return {}


def get_settings() -> Settings:
    """获取应用配置"""
    return Settings()


settings = get_settings()
