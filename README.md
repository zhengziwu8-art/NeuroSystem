# NeuroSystem — 神经科学 LLM Agent 系统

> 📅 最后更新: 2026-07-10

基于 **DeepSeek LLM** + **Function Calling** + **CAVEclient** + **Brian2** 的果蝇（Drosophila）神经科学 AI Agent 系统。  
通过自然语言查询 FlyWire 连接组、运行 Brian2 仿真、分析项目结构。

## ✨ 功能特性

- 🔍 **NL2SQL** — 自然语言查询 MySQL 连接组数据库（`connections_no_threshold` 2200 万条）
- 🌐 **CAVE 实时查询** — 脑区通路、递质分布、神经元分类（FlyWire API）
- 🧠 **FlyWire 连接查询** — 查神经元上下游连接、生成 Neuroglancer 链接
- ⚡ **Brian2 仿真** — 自动生成并执行神经回路仿真代码（子进程运行，避免线程冲突）
- 📊 **架构分析** — AST 扫描项目代码，输出模块依赖图与循环检测报告
- 🎨 **3D 可视化** — Plotly 交互式 3D 神经元连接图（真实 CAVE 坐标数据）
- 💬 **通用问答** — RAG 增强回答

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
        F["FlyWireAgent<br/>连接/仿真/CAVE/3D"]
        G["AnalysisAgent<br/>架构分析"]
        H["ChatAgent<br/>RAG 问答"]
    end
    subgraph 服务
        I["sql_executor.py"]
        J["flywire_service.py"]
        K["simulation_runner.py"]
        L["visualization_3d.py"]
    end
    subgraph 外部
        M["DeepSeek API"]
        N["MySQL (localhost:3306)<br/>connection 105万<br/>connections_no_threshold 2200万"]
        O["CAVEclient<br/>flywire_fafb_public"]
    end

    A --> B & C
    B --> C
    C --> D & M
    C --> E & F & G & H
    E --> I --> N
    F --> J --> O
    F --> K
    F --> L
    G --> P["arch_analyzer.py"]
```

## 🚀 快速开始

```bash
# 1. 安装依赖
cd F:\NeuroSystem\NeuroSystem
pip install -r requirements.txt
pip install -e .

# 2. 配置环境
copy .env.example .env
# 编辑 .env 填入 DEEPSEEK_API_KEY 和 DB_PASSWORD

# 3. 一键启动
python main.py

# 4. 浏览器打开 http://localhost:8501
```

## 📁 项目结构

```
NeuroSystem/
├── main.py                 # 入口
├── .env                    # 环境配置
├── pyproject.toml          # pip install -e . 配置
├── src/
│   ├── agents/             # 4 个 Agent
│   │   ├── base_agent.py
│   │   ├── coordinator.py        # v3 协调器
│   │   ├── neuroscience_agent.py # NL2SQL
│   │   ├── flywire_agent.py      # FlyWire + CAVE + 3D
│   │   ├── analysis_agent.py     # 架构分析
│   │   └── chat_agent.py         # RAG 聊天
│   ├── llm/
│   │   ├── client.py       # DeepSeek API 封装
│   │   ├── api.py          # FastAPI 网关
│   │   └── prompts.py      # SQL 提示词
│   ├── tools/
│   │   ├── definitions.py  # FC 工具定义
│   │   └── db_schema.py    # MySQL 结构
│   ├── services/
│   │   ├── sql_executor.py       # SELECT 执行器（线程安全）
│   │   ├── flywire_service.py    # CAVEclient 封装
│   │   ├── simulation_runner.py  # Brian2 引擎（子进程）
│   │   ├── code_generator.py     # 仿真代码生成
│   │   ├── parameter_mapping.py  # 递质映射
│   │   └── visualization_3d.py   # Plotly 3D 可视化
│   ├── retrieval/
│   │   ├── context_builder.py
│   │   ├── memory_store.py
│   │   └── rule_store.py
│   ├── analysis/
│   │   └── arch_analyzer.py
│   ├── schemas/models.py
│   └── utils/
│       ├── config.py
│       ├── logger.py       # GBK 兼容
│       ├── auth.py         # 用户认证
│       ├── persistence.py  # 对话持久化
│       └── retry.py
├── ui/app.py               # Streamlit 前端
├── docs/
│   ├── architecture.md
│   └── task_rules.md
├── scripts/                # 测试脚本
├── tests/                  # 测试套件
└── data/
    ├── conversations/
    ├── output/
    ├── visualizations/
    └── users.json
```

## 💬 测试查询

| 查询 | 路由 | 数据源 |
|------|------|--------|
| `connection 表有多少条记录？` | nl2sql | MySQL |
| `找出发射 GABA 的突触连接` | nl2sql | MySQL |
| `AL脑区有多少突触` | nl2sql | MySQL |
| `AL脑区的神经递质分布` | cave_query | CAVE |
| `神经元分类统计` | cave_query | CAVE |
| `查询神经元 720575940613865000` | cave_query | CAVE |
| `分析项目的依赖关系` | analyze_architecture | 自动 |
| `展示神经元 720575940613865000 的3D形态` | visualize_neuron | 自动 |

## 🎛️ 数据源切换

UI 提供三种数据源模式：**自动**（LLM 智能路由）、**MySQL**（强制本地数据库）、**CAVE**（强制 FlyWire API）。

## ⚙️ 配置

```env
DEEPSEEK_API_KEY=sk-xxx       # 必需
DB_PASSWORD=root123            # MySQL 密码
ALLOW_TIMEOUT=true
API_QUERY_TIMEOUT=300
```

## 🔧 子命令

```bash
python main.py api       # 仅 API 后端 (port 8000)
python main.py ui        # 仅前端 (port 8501)
python main.py analyze   # 架构分析
python main.py db        # 检查 MySQL
```

## 📄 许可证

MIT
