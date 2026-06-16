# � NeuroSystem — 神经科学 LLM Agent 系统

基于 **DeepSeek LLM** + **Function Calling** + **ChromaDB** 的果蝇神经科学 AI Agent 系统。

## ✨ 功能特性

- 🔍 **NL2SQL** — 自然语言查询 MySQL 连接组数据库（`connection` / `neurons` / `names` 等）
- 🧠 **FlyWire 连接查询** — 查询神经元上下游连接、生成 Neuroglancer 链接
- ⚡ **Brian2 仿真** — 自动生成并执行神经回路仿真代码
- 📊 **架构分析** — AST 扫描项目代码，输出模块依赖图与循环检测报告
- 💬 **通用问答** — 三源 RAG（代码块 + 对话记忆 + 数据库结构）增强

## 🏗️ 系统架构

```mermaid
flowchart TB
    subgraph 入口
        A["main.py<br/>一键启动 / api / ui"]
    end
    subgraph 前端
        B["Streamlit UI<br/>ui/app.py"]
    end
    subgraph 路由
        C["Coordinator v3<br/>FC 意图识别"]
        D["definitions.py<br/>5 个工具定义"]
    end
    subgraph Agent
        E["NeuroscienceAgent<br/>NL2SQL"]
        F["FlyWireAgent<br/>连接/仿真"]
        G["AnalysisAgent<br/>架构分析"]
        H["ChatAgent<br/>RAG 问答"]
    end
    subgraph 服务
        I["sql_executor.py"]
        J["flywire_service.py"]
        K["simulation_runner.py"]
    end
    subgraph 外部
        L["DeepSeek API"]
        M["MySQL (localhost:3306)"]
        N["CAVEclient"]
        O["ChromaDB"]
    end

    A --> B & C
    B --> C
    C --> D & L
    C --> E & F & G & H
    E --> I --> M
    F --> J --> N
    F --> K
    G --> H1["arch_analyzer.py"]
    H --> O
```

## 🚀 快速开始

```bash
# 1. 激活环境
conda activate Neurosystem

# 2. 一键启动（API 后台 + UI 前台）
python main.py

# 3. 浏览器打开
#    http://localhost:8501
```

## 📁 项目结构

```
NeuroSystem/
├── main.py                 # 入口（一键启动 / api / ui / analyze / index）
├── .env                    # 环境配置（密钥等）
├── .env.example            # 配置模板
├── docs/
│   ├── architecture.md     # 完整架构文档（含 Mermaid 图）
│   └── task_rules.md       # 业务规则（自动导入 Chroma）
├── scripts/
│   └── seed_rules.py       # 规则手动导入脚本
├── tests/                  # pytest 测试
│   ├── test_retry.py
│   ├── test_sql_executor.py
│   ├── test_memory_store.py
│   └── test_coordinator.py
├── src/
│   ├── agents/             # 4 个 Agent
│   │   ├── base_agent.py           # 抽象基类（含 token 控制）
│   │   ├── coordinator.py          # v3 协调器（FC 路由）
│   │   ├── neuroscience_agent.py   # NL2SQL Agent
│   │   ├── flywire_agent.py        # FlyWire Agent
│   │   ├── analysis_agent.py       # 架构分析 Agent
│   │   └── chat_agent.py           # RAG 聊天 Agent
│   ├── llm/
│   │   ├── client.py       # DeepSeek API 封装（含重试）
│   │   ├── api.py          # FastAPI 网关（18 端点）
│   │   └── prompts.py      # SQL 生成提示词
│   ├── tools/
│   │   ├── definitions.py  # FC 工具定义（5 个工具）
│   │   └── db_schema.py    # MySQL 结构获取
│   ├── services/
│   │   ├── sql_executor.py       # SELECT 执行器
│   │   ├── flywire_service.py    # CAVEclient 封装
│   │   ├── simulation_runner.py  # Brian2 仿真引擎
│   │   ├── code_generator.py     # 仿真代码生成
│   │   ├── parameter_mapping.py  # 参数映射
│   │   └── visualization_3d.py   # 3D 可视化
│   ├── retrieval/
│   │   ├── context_builder.py    # 三源 RAG 编排
│   │   ├── retriever.py          # 代码块检索
│   │   ├── memory_store.py       # 对话记忆
│   │   ├── rule_store.py         # 业务规则存储
│   │   └── mysql_schema.py       # 数据库结构索引
│   ├── analysis/
│   │   ├── arch_analyzer.py      # AST 架构分析
│   │   └── code_indexer.py       # 代码分块
│   ├── schemas/models.py         # Pydantic 模型
│   └── utils/
│       ├── config.py             # 配置管理（pydantic-settings）
│       ├── logger.py             # 日志（RotatingFileHandler）
│       └── retry.py              # 重试装饰器
└── ui/
    └── app.py              # Streamlit 前端
```

## 💬 测试查询

| 查询 | 路由到 | 预期结果 |
|------|--------|----------|
| `connection 表有多少条记录？` | nl2sql | `COUNT(*) = 1,048,575` |
| `找出发射 GABA 的突触连接` | nl2sql | 返回含 GABA 的连接表 |
| `查询神经元 720575940621039145 的下游连接` | flywire_query | 下游伙伴列表 |
| `为神经元 720575940621039145 运行仿真` | run_simulation | Brian2 仿真输出 |
| `分析项目的依赖关系` | analyze_architecture | 模块依赖图报告 |
| `什么是突触可塑性？` | chat | RAG 增强回答 |

## ⚙️ 配置

编辑 `.env` 文件（参考 `.env.example`）：

```env
DEEPSEEK_API_KEY=sk-your-key     # 必需
DB_PASSWORD=your-password        # MySQL 密码
LLM_MODEL=deepseek-chat
TEMPERATURE=0.1
CHROMA_PERSIST_DIR=data/chroma
```

## 🔧 子命令

```bash
python main.py api       # 仅启动 API 后端
python main.py ui        # 仅启动 Streamlit 前端
python main.py analyze   # 运行架构分析并退出
python main.py index     # 重建代码索引
```

## 🧪 测试

```bash
pytest tests/ -v
```

## 📄 许可证

MIT
        Agent --> R2[📄 Brian2 仿真代码]
        Agent --> R3[🔗 Neuroglancer 链接]
    end
    
    %% 样式定义
    classDef primary fill:#4CAF50,stroke:#333,stroke-width:2px,color:white
    classDef secondary fill:#2196F3,stroke:#333,stroke-width:2px,color:white
    classDef tool fill:#FF9800,stroke:#333,stroke-width:1px
    classDef data fill:#9C27B0,stroke:#333,stroke-width:1px,color:white
    
    class Agent,LLM primary
    class FlyWire,CodeGen,Mapper secondary
    class T1,T2,T3,T4,T5 tool
    class CAVE,VectorDB,Formula,Template data
```