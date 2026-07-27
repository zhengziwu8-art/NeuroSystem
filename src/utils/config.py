"""
[🔴 核心] 配置管理
重要性: ⭐⭐⭐ (所有模块都依赖)
调用方: 几乎所有模块
功能: 使用 pydantic-settings 管理应用配置，支持 .env 覆盖
警告: DEEPSEEK_API_KEY 和 DB_PASSWORD 必须从 .env 加载，不可硬编码
"""
import os

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
except ImportError:
    from pydantic import BaseSettings
    SettingsConfigDict = None
from pydantic import Field


class Settings(BaseSettings):
    """应用配置 — 所有值均可通过 .env 文件或环境变量覆盖"""

    # ── 应用信息 ──────────────────────────────────────────
    APP_NAME: str = "Neuroscience LLM Agent"
    VERSION: str = "1.0.0"

    # ── LLM 配置 (DeepSeek) ──────────────────────────────
    LLM_PROVIDER: str = "deepseek"
    LLM_MODEL: str = "deepseek-v4-flash"       # .env: LLM_MODEL
    DEEPSEEK_API_KEY: str = ""                 # .env: 必需
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    TEMPERATURE: float = 0.1                   # .env: TEMPERATURE
    MAX_TOKENS: int = 4096                     # .env: MAX_TOKENS

    # ── CAVEclient 配置 ──────────────────────────────────
    CAVE_DATASTACK: str = "flywire_fafb_public"
    CAVE_TOKEN_PATH: str = os.path.expanduser("~/.cloudvolume/secrets/cave-secret.json")
    FLYWIRE_DATASET: str = "public"
    FLYWIRE_MATERIALIZATION: str = "latest"
    FLYWIRE_LOD: int = 2
    FLYWIRE_SKELETON_METHOD: str = "auto"
    FLYWIRE_SKELETON_DATASET: int = 783
    FLYWIRE_MORPHOLOGY_FALLBACK_DATASET: str = "flat_783"
    FLYWIRE_CACHE_DIR: str = "data/cache/flywire"
    FLYWIRE_MIRROR_TEMPLATE: str = "FLYWIRE"
    CAVE_PAGE_SIZE: int = 50000
    CAVE_MAX_ROWS: int = 500000
    CAVE_ALLOW_MOCK_DATA: bool = False
    CAVE_FALLBACK_TO_CODEX: bool = True
    CAVE_FAILURE_COOLDOWN_SECONDS: int = 300
    CAVE_FAILURE_COOLDOWN_SECONDS: int = 300
    CODEX_DATASET: str = "fafb"
    CODEX_SNAPSHOT: int = 783
    CODEX_CACHE_DIR: str = "data/cache/flywire/codex"
    CODEX_DOWNLOAD_TIMEOUT: int = 300

    # ── 向量数据库配置 ────────────────────────────────────
    VECTOR_DB_PATH: str = "data/vector_db"     # .env: VECTOR_DB_PATH
    CHROMA_PERSIST_DIR: str = "data/chroma"    # .env: CHROMA_PERSIST_DIR
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # ── MySQL 数据库配置 ─────────────────────────────────
    DATABASE_URL: str = "mysql+pymysql://root:@localhost:3306/flywire"
    DB_HOST: str = "localhost"                 # .env: DB_HOST
    DB_PORT: int = 3306                        # .env: DB_PORT
    DB_USER: str = "root"                      # .env: DB_USER
    DB_PASSWORD: str = ""                      # .env: DB_PASSWORD（必需）
    DB_NAME: str = "flywire"                   # .env: DB_NAME
    # MYSQL_BIN_PATH / MYSQL_SERVICE_NAME 已废弃（自启动已移除）

    # ── 日志配置 ─────────────────────────────────────────
    LOG_LEVEL: str = "INFO"                    # .env: LOG_LEVEL
    LOG_FILE: str = "logs/neurosystem.log"     # .env: LOG_FILE

    # ── 服务配置 ─────────────────────────────────────────
    API_HOST: str = "127.0.0.1"                # .env: API_HOST
    API_PORT: int = 8000                       # .env: API_PORT
    FRONTEND_PORT: int = 8501                  # .env: FRONTEND_PORT

    # ── 仿真参数 — 神经元 ────────────────────────────────
    DEFAULT_TAU: float = 10.0                  # .env: DEFAULT_TAU
    DEFAULT_V_REST: float = -70.0              # .env: DEFAULT_V_REST
    DEFAULT_V_THRESHOLD: float = -50.0         # .env: DEFAULT_V_THRESHOLD
    DEFAULT_V_RESET: float = -65.0             # .env: DEFAULT_V_RESET

    # ── 仿真参数 — 突触 ──────────────────────────────────
    # SYNAPSE_SCALING_FACTOR: float = 0.05          # .env: SYNAPSE_SCALING_FACTOR（原 SYNAPSE_WEIGHT_SCALE 已废弃合并至此）
    SYNAPSE_SCALING_FACTOR: float = 0.05
    SYNAPSE_SATURATION_THRESHOLD: float = 20.0 # .env: SYNAPSE_SATURATION_THRESHOLD

    # ── 仿真参数 — 运行 ──────────────────────────────────
    DEFAULT_SIMULATION_DURATION: float = 100.0 # .env: DEFAULT_SIMULATION_DURATION
    DEFAULT_SIMULATION_DT: float = 0.1         # .env: DEFAULT_SIMULATION_DT
    DEFAULT_INPUT_CURRENT: float = 20.0        # .env: DEFAULT_INPUT_CURRENT
    SIMULATION_TIMEOUT_SECONDS: int = 120      # .env: 子进程运行超时
    SIMULATION_MAX_NEURONS: int = 500          # .env: 本地演示电路规模上限

    # ── 输出目录 ─────────────────────────────────────────
    OUTPUT_DIR: str = "data/output"            # .env: OUTPUT_DIR

    # ── UI / API 配置 ────────────────────────────────────
    API_QUERY_TIMEOUT: int = 300               # .env: API_QUERY_TIMEOUT（多步调用需更长超时）
    COORDINATOR_MAX_RETRIES: int = 3           # .env: COORDINATOR_MAX_RETRIES（Agent 自省重试次数）
    CAVE_QUERY_LIMIT: int = 200000             # .env: CAVE_QUERY_LIMIT（CAVE 神经纤维网查询行数上限）
    SQL_MAX_ROWS: int = 100                    # .env: SQL_MAX_ROWS（SQL 查询最大返回行数）
    DB_SCHEMA_CACHE_TTL: int = 300             # .env: DB_SCHEMA_CACHE_TTL（Schema 缓存秒数）
    ALLOW_TIMEOUT: bool = True                  # .env: ALLOW_TIMEOUT（是否启用查询超时）
    CHART_LANGUAGE: str = "zh"                  # .env: CHART_LANGUAGE（图表语言: zh=中文, en=English）

    # ── 系统提示词 ───────────────────────────────────────
    SYSTEM_PROMPT: str = (
        "你是一位果蝇神经科学 AI 专家，精通连接组学、计算神经科学、"
        "FlyWire CAVE 与 Codex。请理解连续对话并主动完成可执行操作；"
        "问题不在示例中时也要分析回答，真实数据必须注明来源且不得编造。"
    )

    # ── 调试模式 ─────────────────────────────────────────
    # DEBUG is commonly defined by IDEs as values such as "release".  Use an
    # application-specific alias so those unrelated variables cannot break imports.
    DEBUG: bool = Field(default=False, validation_alias="NEURO_DEBUG")

    if SettingsConfigDict is not None:
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            extra="ignore",
        )
    else:  # pragma: no cover - compatibility with legacy Pydantic deployments
        class Config:
            env_file = ".env"
            env_file_encoding = "utf-8"
            extra = "ignore"

    def validate_required(self) -> None:
        """启动时验证必要配置，缺少则给出明确提示（不阻断启动）"""
        missing = []
        if not self.DEEPSEEK_API_KEY:
            missing.append("DEEPSEEK_API_KEY")
        if not self.DB_PASSWORD:
            missing.append("DB_PASSWORD (如 MySQL 无需密码可忽略)")
        if missing:
            import logging
            logging.warning(
                f"必要配置缺失（不影响启动，但部分功能不可用）: {', '.join(missing)}\n"
                f"请创建 .env 文件：\n"
                f"  DEEPSEEK_API_KEY=sk-xxx\n"
                f"  DB_PASSWORD=xxx"
            )


def get_settings() -> Settings:
    """获取应用配置（单例）"""
    s = Settings()
    s.validate_required()
    return s


settings = get_settings()
