# NeuroSystem — 神经科学 LLM Agent 系统

> 📅 最后更新: 2026-07-09

基于 **DeepSeek LLM** + **Function Calling** + **ChromaDB** 的果蝇神经科学 AI Agent 系统。

## ✨ 功能特性

- 🔍 **NL2SQL** — 自然语言查询 MySQL 连接组数据库（`connections_no_threshold` 2200 万条）
- 🌐 **CAVE 实时查询** — 脑区通路、递质分布、神经元分类（FlyWire API）
- 🧠 **FlyWire 连接查询** — 查神经元上下游连接、生成 Neuroglancer 链接
- ⚡ **Brian2 仿真** — 自动生成并执行神经回路仿真代码（exponential_euler）
- 📊 **架构分析** — AST 扫描项目代码，输出模块依赖图与循环检测报告
- 💬 **通用问答** — 三源 RAG（代码块 + 对话记忆 + 数据库结构）增强

## 🏗️ 系统架构

```mermaid
flowchart TB
    subgraph 入口
        A["main.py<br/>一键启动 / api / ui"]
    end
    subgraph 前端
        B["Streamlit UI<br/>ui/app.py<br/>数据源 自动/MySQL/CAVE"]
    end
    subgraph 路由
        C["Coordinator v3<br/>FC 意图识别"]
        D["definitions.py<br/>6 个工具定义"]
    end
    subgraph Agent
        E["NeuroscienceAgent<br/>NL2SQL"]
        F["FlyWireAgent<br/>连接/仿真/CAVE"]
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
        M["MySQL (localhost:3306)<br/>connection 105万<br/>connections_no_threshold 2200万"]
        N["CAVEclient<br/>flywire_fafb_public"]
        O["ChromaDB<br/>data/chroma"]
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
# 1. 安装项目（可编辑模式，零 sys.path 配置）
cd F:\NeuroSystem\NeuroSystem
pip install -e .

# 2. 配置环境
copy .env.example .env
# 编辑 .env 填入 DEEPSEEK_API_KEY 和 DB_PASSWORD

# 3. 一键启动（API 后台 + UI 前台）
python main.py

# 4. 浏览器打开
#    http://localhost:8501
```

## 📁 项目结构

```
NeuroSystem/
├── main.py                 # 入口（一键启动 / api / ui / analyze / index / db）
├── .env                    # 环境配置（密钥等）
├── .gitignore              # 文件排除（含 .env 防泄漏）
├── pyproject.toml          # pip install -e . 配置
├── docs/
│   ├── architecture.md     # 完整架构文档（含 Mermaid 图）
│   └── task_rules.md       # 业务规则（自动导入 Chroma）
├── scripts/                # 工具脚本（报表/规则导入/测试）
├── tests/
│   ├── smoke/              # 冒烟测试
│   ├── integration/        # 集成测试
│   ├── evaluation/         # 质量评测
│   └── unit/               # 单元测试
├── src/
│   ├── agents/             # 4 个 Agent
│   │   ├── base_agent.py         # 抽象基类
│   │   ├── coordinator.py        # v3 协调器（FC 路由 + 自省循环）
│   │   ├── neuroscience_agent.py # NL2SQL Agent（100% 准确率）
│   │   ├── flywire_agent.py      # FlyWire Agent + CAVE 查询
│   │   ├── analysis_agent.py     # 架构分析 Agent
│   │   └── chat_agent.py         # RAG 聊天 Agent
│   ├── llm/
│   │   ├── client.py       # DeepSeek API 封装（含重试）
│   │   ├── api.py          # FastAPI 网关（18 端点）
│   │   └── prompts.py      # SQL 生成提示词
│   ├── tools/
│   │   ├── definitions.py  # FC 工具定义（6 个工具：含 cave_query）
│   │   └── db_schema.py    # MySQL 结构获取（含缓存）
│   ├── services/
│   │   ├── sql_executor.py       # SELECT 执行器（含多语句防护）
│   │   ├── flywire_service.py    # CAVEclient 封装（含通路/递质查询）
│   │   ├── simulation_runner.py  # Brian2 仿真引擎
│   │   ├── code_generator.py     # 仿真代码生成（exponential_euler）
│   │   ├── parameter_mapping.py  # 31 种递质映射 + 生物多样性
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
    └── app.py              # Streamlit 前端（含数据源切换）
```

## 💬 测试查询

| 查询 | 路由到 | 预期结果 | 数据源 |
|------|--------|----------|--------|
| `connection 表有多少条记录？` | nl2sql | `1,048,575` | MySQL |
| `找出发射 GABA 的突触连接` | nl2sql | 含 GABA 的连接表 | MySQL |
| **`AL脑区到MB脑区的通路`** | **nl2sql** | **30,263 条** | **MySQL(新表)** |
| `AL脑区的神经递质分布` | cave_query | ACH 46.9% / GABA 16% | CAVE |
| `神经元分类统计` | cave_query | 6,934 神经元 + 5 种分类 | CAVE |
| `查询神经元 720575940630479697 的下游` | flywire_query | 118 条下游伙伴 | CAVE |
| `为神经元 720575940630479697 运行仿真` | run_simulation | Brian2 仿真输出 | CAVE |
| `分析项目的依赖关系` | analyze_architecture | 模块依赖图报告 | - |
| `什么是突触可塑性？` | chat | RAG 增强回答 | - |

## 🎛️ 数据源切换

UI 面板提供三种模式（输入框上方）：

| 模式 | 说明 |
|------|------|
| **自动** | LLM 智能选择工具 |
| **MySQL** | 强制走本地数据库（含 2200 万行 `connections_no_threshold` 表） |
| **CAVE** | 强制走 FlyWire CAVE API（脑区通路/递质分布/分类统计） |

## ⚙️ 配置

编辑 `.env` 文件（参考 `.env.example`）：

```env
DEEPSEEK_API_KEY=sk-your-key     # 必需
DB_PASSWORD=your-password        # MySQL 密码
LLM_MODEL=deepseek-chat
TEMPERATURE=0.1
CHROMA_PERSIST_DIR=data/chroma
CAVE_DATASTACK=flywire_fafb_public
```

## 🔧 子命令

```bash
python main.py api       # 仅启动 API 后端
python main.py ui        # 仅启动 Streamlit 前端
python main.py analyze   # 运行架构分析并退出
python main.py index     # 重建代码索引
python main.py db        # 检查 MySQL 连接
```

## 🧪 测试

```bash
# 单元测试（pytest）
pytest tests/unit/ -v

# 全链路测试
python scripts/test_full_chain.py
python scripts/test_cave_full.py

# 冒烟测试
python tests/run_all.py
```

## 📄 许可证

MIT