# NeuroSystem 项目完整总结（供 AI 讨论用）

## 一、项目定位

**NeuroSystem** 是一个基于 **DeepSeek LLM** + **CAVEclient** + **Brian2** 的**神经科学 AI Agent 系统**，目标是通过自然语言对话完成果蝇连接组查询、神经仿真代码生成和 3D 可视化。

---

## 二、项目结构总览

```
NeuroSystem/
├── main.py                     # ⭐ 系统唯一入口 (CLI 网关: api/ui/analyze/index/db)
├── requirements.txt            # 依赖清单
├── .env                        # 环境配置
├── .env.example                # 配置模板
├── configs/                    # 📦 YAML 配置文件
├── scripts/                    # 📦 工具脚本 (报表/规则导入等)
│   ├── report_charts.py        # 项目报表图表生成
│   ├── seed_rules.py           # 规则导入脚本
│   └── func_test.py            # 功能测试
├── tests/                      # 🧪 测试套件
│   ├── smoke/                  # 冒烟测试
│   ├── integration/            # 集成测试
│   ├── evaluation/             # 质量评测
│   └── unit/                   # 单元测试
├── tools/                      # 📦 独立工具
│   ├── benchmark.py
│   └── show_3d.py
├── docs/                       # 📚 文档
│   ├── architecture.md
│   ├── task_rules.md
│   └── charts/                 # 自动生成的架构图表
├── logs/                       # 日志文件
├── data/
│   ├── chroma/                 # ChromaDB 持久化目录
│   └── output/                 # 仿真代码输出
│       ├── simulations/
│       └── visualizations/
├── chroma_memory/              # ChromaDB 会话记忆
├── _archived/                  # 🗑 旧版实验性脚本归档
│
├── src/
│   ├── utils/
│   │   ├── config.py           # ⭐ 全局配置中心 (pydantic-settings, 加载 .env)
│   │   ├── logger.py           # ⭐ 统一日志系统
│   │   └── retry.py            # 指数退避重试装饰器
│   ├── llm/
│   │   ├── api.py              # ⭐ FastAPI 后端网关 (18 端点)
│   │   ├── client.py           # ⭐ LLM 客户端 (OpenAI SDK → DeepSeek)
│   │   └── prompts.py          # ⭐ NL2SQL 系统提示词
│   ├── agents/
│   │   ├── base_agent.py       # 📦 Agent 抽象基类 (含 token 控制)
│   │   ├── coordinator.py      # ⭐ v3 协调器 (FC 意图路由)
│   │   ├── neuroscience_agent.py # ⭐ NL2SQL Agent
│   │   ├── flywire_agent.py    # FlyWire 连接查询 Agent
│   │   ├── analysis_agent.py   # 架构分析 Agent
│   │   └── chat_agent.py       # RAG 聊天 Agent
│   ├── services/
│   │   ├── sql_executor.py     # ⭐ MySQL SELECT 执行器
│   │   ├── flywire_service.py  # ⭐ CAVEclient 封装
│   │   ├── simulation_runner.py # ⭐ Brian2 仿真引擎
│   │   ├── code_generator.py   # ⭐ Brian2 代码生成 (Jinja2)
│   │   ├── parameter_mapping.py # 突触数量→仿真权重映射
│   │   └── visualization_3d.py # 📦 3D 可视化 (Plotly)
│   ├── tools/
│   │   ├── definitions.py      # FC 工具定义 (5 个)
│   │   └── db_schema.py        # 📦 MySQL 表结构获取
│   ├── retrieval/
│   │   ├── context_builder.py  # 三源 RAG 编排
│   │   ├── retriever.py        # 代码块检索 (Chroma)
│   │   ├── memory_store.py     # 对话记忆 (Chroma)
│   │   ├── rule_store.py       # 业务规则存储
│   │   └── mysql_schema.py     # 数据库结构索引
│   ├── analysis/
│   │   ├── arch_analyzer.py    # AST 架构分析
│   │   └── code_indexer.py     # 代码分块索引
│   └── schemas/
│       └── models.py           # Pydantic 数据模型
└── ui/
    └── app.py                  # ⭐ Streamlit 前端
```
│       ├── short_term.py       # 📦 短期记忆 (deque, 已实现但无人用)
│       └── long_term.py        # 📦 长期记忆 (JSON持久化, 已实现但无人用)
├── ui/app.py                   # ⭐ Streamlit 前端 (DeepSeek 风格)
├── data/chroma/                # ChromaDB 持久化目录
├── data/output/                # 仿真代码输出目录
├── output/simulations/         # 另一处仿真代码输出
├── logs/                       # 日志
└── _archived/                  # 🗑 旧版实验性脚本归档
```

---

## 三、当前实际运行的逻辑链路

### 链路 1: NL2SQL Agent（唯一完整运行的链路）

```
用户输入 → Streamlit UI (HTTP) → FastAPI POST /query → Coordinator → NeuroscienceAgent
    │
    ├─ 1. 获取 DB Schema (pymysql → MySQL flywire 库)
    ├─ 2. 调用 LLM (DeepSeek API) + NL2SQL Prompt
    ├─ 3. 返回 SQL 字符串
    └─ 关键问题: NeuroscienceAgent 虽然导入了 flywire_service/parameter_mapper/code_generator,
                 但 一 个 都 没 用 → 它本质是纯 NL2SQL 执行器
```

### 链路 2: 3D 可视化端点（部分运行，与链路1独立）

```
FastAPI GET /visualize/neuron/{id} 等 → Visualization3DService
    ├─ 尝试 CAVEclient 获取真实 mesh
    └─ 失败则回退到 Plotly 演示模式 (随机生成假数据)
```

### 链路 3: Function Calling 工具链（已在 Coordinator v3 中接通）

```
src/tools/definitions.py 定义了 5 个 FC 工具:
  - nl2sql              (自然语言→SQL→MySQL 执行) ✅ 已接通
  - flywire_query       (CAVEclient 下游/上游查询) ✅ 已接通
  - run_simulation      (Brian2 仿真代码生成+执行) ✅ 已接通
  - analyze_architecture (AST 项目架构分析)        ✅ 已接通
  - chat                (三源 RAG 通用问答)         ✅ 已接通
  
路由: Coordinator v3 → LLM detect_intent() → 选工具 → 映射到对应 Agent
```

### 已整合/移除的旧模块

```
🗑 src/tools/langchain_tools.py  — 已移除，被 definitions.py 替代
🗑 src/knowledge/               — 已重构为 src/retrieval/
🗑 src/database/db_manager.py   — SQLite 管理器，未接通
🗑 src/memory/                  — 已重构为 src/retrieval/memory_store.py
```

---

## 四、健壮性问题清单

### 🔴 严重问题

| # | 问题 | 位置 | 状态 |
|---|------|------|------|
| 1 | **API 密钥硬编码** | `src/utils/config.py` 曾有硬编码密钥 | ✅ 已修复，现在密钥从 `.env` 读取 |
| 2 | **MySQL 密码硬编码** | `config.py` / `db_schema.py` / `langchain_tools.py` 曾有 `password="root123"` | ✅ 已修复，均已改用 settings 配置 |
| 3 | **NeuroscienceAgent 名不副实** | 导入了全部服务但只用 NL2SQL，名字误导后续开发 | ❌ 待重构 |
| 4 | **旧 LangChain 工具层** | `langchain_tools.py` 已移除，由 `definitions.py` (5个 FC 工具) 替代并接通 Coordinator v3 | ✅ 已重构并接通 |

### 🟡 中等问题

| # | 问题 | 说明 |
|---|------|------|
| 5 | **配置系统混乱** | config.yaml / Settings类 / .env 三种来源，值互不一致 (yaml 写 gpt-4, Settings 写 deepseek-chat) |
| 6 | **导入路径混用** | neuroscience_agent.py 中既有相对导入又有绝对导入 |
| 7 | **run_simulation 工具参数校验** | 仿真参数传递需验证与 settings 一致性 |
| 8 | **旧工具残留** | `langchain_tools.py` 已移除，但 `LocalPathwayQueryTool` 的脑区查询逻辑未迁移 |
| 9 | **硬编码路径** | VectorStore/DatabaseManager/Visualization3DService 都硬编码默认路径，未用 settings |

### 🟢 轻微问题

| # | 问题 | 状态 |
|---|------|------|
| 10 | Brian2 模板重复 (templates/ 和 services/ 各有一份) | ❌ 未处理 |
| 11 | **_archived/ 目录的开发残留** (原 `_others/` + `tokentest.py`) | ✅ 已归档清理 |
| 12 | **MySQL 自启动已移除** | `main.py` / `report_charts.py` / `run_all.py` 中的自动启停逻辑已删除 |

---

## 五、推荐重构路线（按优先级）

### P0 - 安全与架构修复
1. 从 `config.py` 移除硬编码密钥，仅从 `.env` 读取
2. 将 `NeuroscienceAgent` 拆分为 `NL2SQLAgent` 和真正的 `NeuroscienceAgent`
3. 将 `langchain_tools.py` 的 6 个工具接入 AgentExecutor/LangGraph 工作流

### P1 - 核心功能迭代
4. 重构 `Coordinator` 为意图路由中心 (判断用户想查 SQL / 查 FlyWire / 生成仿真 / 可视化)
5. 修复 `GenerateSimulationTool` 的 bug 并接通
6. 整合 `/query` 端点使其能触发 FlyWire 查询和仿真生成

### P2 - 连通孤立模块
7. `memory/` 模块接入 Agent 对话流程
8. `knowledge/` 模块接入 RAG 增强
9. `database/db_manager.py` 接入实际使用

### P3 - 清理优化
10. 合并 Brian2 模板
11. 统一配置体系 (废弃 config.yaml)
12. 清理开发残留文件
13. 补充更多单元测试

---

## 六、外部代码分析结果

有一个独立开发的 `step5_architecture_analysis.py`（CLI 单文件工具），包含 4 个值得提取到 NeuroSystem 的能力模块：

| 能力 | 提取目标 | 优先级 |
|------|----------|--------|
| **AST 代码分块索引** (`extract_code_chunks` + `build_project_code_index`) | `src/knowledge/code_indexer.py` | P0 |
| **项目架构分析器** (`ProjectAnalyzer` 类) | `src/analysis/arch_analyzer.py` | P1 |
| **三源 RAG 检索** (对话历史 + 代码块 + 数据库结构) | 增强 `src/knowledge/retriever.py` | P1 |
| **Token 预算控制** + **防幻觉 Prompt 工程** | `src/utils/` + `src/llm/prompts.py` | P2 |

---

## 七、技术栈清单

```
Python 3.10+
DeepSeek API  (via OpenAI SDK)
FastAPI + Uvicorn (后端网关)
Streamlit (前端 UI)
CAVEclient (FlyWire 连接组查询)
Brian2 (神经仿真)
LangChain (Agent 工具框架 - 待启用)
ChromaDB (向量数据库 - 待启用)
Sentence-Transformers (嵌入模型)
Plotly (3D 可视化)
Jinja2 (代码模板)
MySQL + pymysql (本地连接组数据库)
SQLite (本地会话/缓存存储)
Pydantic (数据验证)
```

---

## 八、关键设计决策待讨论

1. **两条业务线如何共存？** NL2SQL (已完成) vs FlyWire+Brian2 Agent (待开发) → 分两个 Agent 还是合并？
2. **LangChain 框架是否值得保留？** 当前 LangChain 工具层完全空转，是否换用更轻量的方案？
3. **记忆系统如何接入？** 短期记忆 (对话内), 长期记忆 (跨会话), 向量记忆 (RAG) 三者的层次关系？
4. **配置统一方案？** 废弃 config.yaml, 统一用 pydantic-settings + .env？
5. **单体 vs 微服务？** 当前 main.py 的 `all` 模式只打印提示，是否值得用 multiprocessing/Docker 拆分？
6. **step5.py 的 AST 索引 + 架构分析是否值得整合？** 见第六节分析。
