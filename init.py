"""系统初始化脚本"""
import os
import sys
from pathlib import Path


def init_system():
    """初始化系统"""
    print("=" * 60)
    print("🧠 NeuroSystem 神经科学 Agent 系统初始化")
    print("=" * 60)
    
    # 1. 创建必要的目录
    print("\n📁 创建目录结构...")
    directories = [
        "data",
        "data/chroma",
        "data/output",
        "data/visualizations",
        "logs",
        "output",
        "output/simulations",
    ]
    
    for dir_path in directories:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
        print(f"   ✓ {dir_path}/")
    
    # 2. 检查/创建 .env 文件
    print("\n🔧 检查配置文件...")
    if not Path(".env").exists():
        env_content = """# DeepSeek API 配置
DEEPSEEK_API_KEY=sk-fe748bd53ab84387b9d042a530c6a096
DEEPSEEK_BASE_URL=https://api.deepseek.com

# LLM 配置
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-chat
TEMPERATURE=0.7
MAX_TOKENS=4096

# 服务配置
API_HOST=127.0.0.1
API_PORT=8000
FRONTEND_PORT=8501

# 日志配置
LOG_LEVEL=INFO
DEBUG=False

# CAVE 配置
CAVE_DATASTACK=flywire_fafb_production
"""
        with open(".env", "w", encoding="utf-8") as f:
            f.write(env_content)
        print("   ✓ 已创建 .env 配置文件")
    else:
        print("   ✓ .env 已存在")
    
    # 3. 初始化数据库
    print("\n💾 初始化数据库...")
    try:
        sys.path.insert(0, str(Path(__file__).parent / "src"))
        from src.database import get_db_manager
        db = get_db_manager()
        print(f"   ✓ SQLite 数据库已初始化: {db.db_path}")
    except Exception as e:
        print(f"   ⚠ 数据库初始化失败: {e}")
    
    # 4. 初始化向量数据库
    print("\n🔍 初始化向量数据库...")
    try:
        from src.knowledge import get_vector_store
        vs = get_vector_store()
        vs.populate_brain_regions()
        print("   ✓ ChromaDB 向量数据库已初始化")
        print("   ✓ 已填充脑区知识库")
    except Exception as e:
        print(f"   ⚠ 向量数据库初始化跳过: {e}")
        print("     (可选功能，不影响核心功能)")
    
    # 5. 检查依赖
    print("\n📦 检查核心依赖...")
    dependencies = {
        "openai": "OpenAI SDK (LLM 调用)",
        "fastapi": "FastAPI (API 服务)",
        "uvicorn": "Uvicorn (ASGI 服务器)",
        "streamlit": "Streamlit (Web UI)",
        "requests": "Requests (HTTP 客户端)",
        "pydantic": "Pydantic (数据验证)",
        "numpy": "NumPy (数值计算)",
        "plotly": "Plotly (3D 可视化)",
    }
    
    optional_deps = {
        "caveclient": "CAVEclient (FlyWire 数据查询)",
        "meshparty": "meshparty (神经元 mesh)",
        "brian2": "Brian2 (神经仿真)",
        "chromadb": "ChromaDB (向量数据库)",
        "langchain": "LangChain (Agent 框架)",
        "jinja2": "Jinja2 (模板引擎)",
    }
    
    print("   核心依赖:")
    for pkg, desc in dependencies.items():
        try:
            __import__(pkg.replace("-", "_"))
            print(f"     ✓ {desc}")
        except ImportError:
            print(f"     ✗ {desc} - 未安装")
    
    print("   可选依赖:")
    for pkg, desc in optional_deps.items():
        try:
            __import__(pkg.replace("-", "_"))
            print(f"     ✓ {desc}")
        except ImportError:
            print(f"     ○ {desc} - 未安装 (可选)")
    
    # 6. 验证 API 配置
    print("\n🔑 验证 API 配置...")
    try:
        from src.utils.config import settings
        
        if settings.DEEPSEEK_API_KEY and len(settings.DEEPSEEK_API_KEY) > 10:
            print(f"   ✓ DeepSeek API Key 已配置")
            print(f"   ✓ API Base URL: {settings.DEEPSEEK_BASE_URL}")
            print(f"   ✓ 模型: {settings.LLM_MODEL}")
        else:
            print("   ⚠ 请在 .env 中配置 DEEPSEEK_API_KEY")
    except Exception as e:
        print(f"   ⚠ 配置验证失败: {e}")
    
    # 完成
    print("\n" + "=" * 60)
    print("✅ 初始化完成！")
    print("=" * 60)
    print("\n📖 使用方法:")
    print("   启动 API 服务:  python main.py api")
    print("   启动 Web UI:    python main.py ui")
    print("   测试 Agent:     python main.py test")
    print("\n🌐 访问地址:")
    print("   API 文档:  http://localhost:8000/docs")
    print("   Web UI:    http://localhost:8501")
    print()


if __name__ == "__main__":
    init_system()
