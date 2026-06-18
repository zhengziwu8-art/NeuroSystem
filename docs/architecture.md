# NeuroSystem — 系统架构文档

> 版本: 1.0.0 | 最后更新: 2026-06-18

---

## 一、总体架构

```mermaid
flowchart TB
    subgraph 入口层
        A1["main.py<br/>一键启动 / api / ui"]
    end

    subgraph 前端层
        B1["ui/app.py<br/>Streamlit 前端"]
    end

    subgraph 网关层
        C1["api.py<br/>FastAPI (18 routes)"]
        C2["schemas/models.py<br/>Pydantic 模型"]
    end

    subgraph 路由层
        D1["tools/definitions.py<br/>5 个 Function Calling 工具定义"]
        D2["llm/client.py<br/>LLMClient.detect_intent()<br/>→ LLM 选工具"]
        D3["coordinator.py<br/>Coordinator v3<br/>工具→Agent 映射"]
    end

    subgraph Agent层
        E1["NeuroscienceAgent<br/>NL2SQL → SQL 生成"]
        E2["FlyWireAgent<br/>连接查询 / 仿真"]
        E3["AnalysisAgent<br/>架构分析报告"]
        E4["ChatAgent<br/>通用问答 (RAG)"]
    end

    subgraph 服务层
        F1["sql_executor.py<br/>MySQL SELECT 执行"]
        F2["flywire_service.py<br/>CAVEclient 封装"]
        F3["simulation_runner.py<br/>Brian2 仿真引擎"]
        F4["code_generator.py<br/>Brian2 代码生成"]
        F5["visualization_3d.py<br/>3D 可视化"]
    end

    subgraph RAG引擎_检索层
        G1["context_builder.py<br/>三源 RAG 编排"]
        G2["retriever.py<br/>代码块检索 (Chroma)"]
        G3["memory_store.py<br/>对话记忆 (Chroma)"]
        G4["mysql_schema.py<br/>数据库结构索引"]
    end

    subgraph 分析层
        H1["arch_analyzer.py<br/>AST 架构分析"]
        H2["code_indexer.py<br/>代码块分块"]
    end

    subgraph 外部服务
        I1["DeepSeek API<br/>deepseek-chat"]
        I2["MySQL (localhost:3306)<br/>flywire 数据库"]
        I3["CAVEclient<br/>FlyWire 连接组"]
        I4["ChromaDB<br/>./chroma_memory"]
    end

    %% 连接关系
    A1 --> B1
    A1 --> C1
    B1 --> C1
    C1 --> C2
    C1 --> D3
    D3 --> D1
    D3 --> D2
    D1 --> D2
    D2 --> I1

    D3 --> E1 & E2 & E3 & E4

    E1 --> F1
    F1 --> I2

    E2 --> F2
    E2 --> F3
    E2 --> F4
    F2 --> I3
    F3 --> F4

    E4 --> G1
    G1 --> G2 & G3 & G4
    G2 --> I4
    G3 --> I4
    G4 --> I2

    E3 --> H1
    E3 --> H2
```

---

## 模块职责说明

### 入口层
| 文件 | 职责 |
|------|------|
| `main.py` | 双模式入口：无参数=一键启动(API后端+Streamlit前端)，有参数=子命令(api/ui/analyze/index) |

### 前端层
| 文件 | 职责 |
|------|------|
| `ui/app.py` | Streamlit 聊天界面，提供对话/架构分析/设置面板，通过 HTTP 请求 API 后端 |

### 网关层
| 文件 | 职责 |
|------|------|
| `src/llm/api.py` | FastAPI 后端，18 个 REST 端点（query/chat/analyze/reindex/visualize/session），延迟初始化 2.8s 启动 |
| `src/schemas/models.py` | Pydantic 请求/响应模型定义 |

### 路由层（核心）
| 文件 | 职责 |
|------|------|
| `src/tools/definitions.py` | 定义 5 个 OpenAI Function Calling 工具（nl2sql, flywire_query, run_simulation, analyze_architecture, chat）及其 JSON Schema |
| `src/llm/client.py` | LLM 客户端封装，提供 `chat()`, `generate()`, `detect_intent()`（FC 路由），内置指数退避重试 |
| `src/agents/coordinator.py` | v3 协调器：加载记忆→LLM 选工具→映射 Agent→执行→保存记忆 |

### Agent 层
| 文件 | 职责 |
|------|------|
| `src/agents/base_agent.py` | 抽象基类，定义 `execute()` 接口和工具注册管理 |
| `src/agents/neuroscience_agent.py` | NL2SQL Agent：自然语言→LLM→SQL→MySQL 执行→格式化结果，带多层 SQL 安全校验 |
| `src/agents/flywire_agent.py` | FlyWire Agent：关键词路由到 CAVEclient（上下游/Neuroglancer）或 Brian2 仿真 |
| `src/agents/analysis_agent.py` | 架构分析 Agent：AST 扫描项目文件，生成模块依赖图+循环检测报告（自动缓存） |
| `src/agents/chat_agent.py` | 通用聊天 Agent：三源 RAG（代码块+对话记忆+DB 结构）增强 LLM 回答 |

### 服务层
| 文件 | 职责 |
|------|------|
| `src/services/sql_executor.py` | MySQL SELECT 执行器，返回格式化表格/JSON，只允许 SELECT 语句 |
| `src/services/flywire_service.py` | CAVEclient 封装，提供上下游连接/位置/Neuroglancer 查询（生产 403 时 mock fallback） |
| `src/services/simulation_runner.py` | Brian2 仿真引擎：代码写入文件→exec() 隔离执行→捕获 stdout/stderr |
| `src/services/code_generator.py` | 使用 Jinja2 模板根据神经回路数据生成 Brian2 仿真代码 |
| `src/services/parameter_mapping.py` | SimulationConfig 数据类与突触权重→电导参数的映射器 |
| `src/services/visualization_3d.py` | Plotly/trimesh 3D 可视化（神经元网格+突触+骨架），由 api.py 的 visualize/* 端点调用 |

### RAG 引擎
| 文件 | 职责 |
|------|------|
| `src/retrieval/context_builder.py` | 三源 RAG 编排器：协调代码块/对话记忆/DB 结构检索，带 token 预算截断 |
| `src/retrieval/retriever.py` | 代码块索引器：扫描项目中 .py 文件，分块后存入 Chroma |
| `src/retrieval/memory_store.py` | 对话记忆：用户-AI 对话存入 Chroma，支持语义检索，带重试机制 |
| `src/retrieval/mysql_schema.py` | MySQL 表结构索引器：将表结构描述存入 Chroma，支持语义匹配 |

### 分析层
| 文件 | 职责 |
|------|------|
| `src/analysis/arch_analyzer.py` | ProjectAnalyzer：AST 扫描所有 .py 文件，构建模块依赖图，检测循环依赖 |
| `src/analysis/code_indexer.py` | 代码分块工具：将 Python 文件按类/函数分割为语义块 |

### 工具层
| 文件 | 职责 |
|------|------|
| `src/utils/config.py` | pydantic-settings 配置管理，所有值可被 .env 覆盖，启动时验证必要配置（DEEPSEEK_API_KEY、DB_PASSWORD） |
| `src/utils/logger.py` | RotatingFileHandler 日志（10MB 轮转×5），同时输出到控制台和文件 |
| `src/utils/retry.py` | 通用指数退避重试装饰器，支持超时检测和异常类型过滤，应用于 LLM/SQL/Chroma 调用 |

---

## 关键调用路径

### NL2SQL 查询
```
用户 → Streamlit → POST /query → Coordinator.process_query()
  → MemoryStore.query() 加载历史
  → LLM.detect_intent() → 返回 nl2sql
  → NeuroscienceAgent.execute()
    → LLM 生成 SQL
    → SQLExecutor.execute(SELECT ...) → MySQL
    → 格式化结果
  → MemoryStore.save() 保存对话
  → 返回给前端
```

### FlyWire 查询
```
用户 → Streamlit → POST /query → Coordinator.process_query()
  → LLM.detect_intent() → 返回 flywire_query
  → FlyWireAgent.execute(task)
    → 关键词路由: 下游/上游/Neuroglancer/仿真
    → flywire_service.get_downstream_partners(id) → CAVEclient
    → 或 code_generator → simulation_runner.run()
  → 返回结果给前端
```

### 通用对话
```
用户 → Streamlit → POST /query → Coordinator.process_query()
  → LLM.detect_intent() → 返回 chat
  → ChatAgent.execute(task)
    → ContextBuilder.build(task)
      → MemoryStore.query() 检索对话记忆
      → CodeRetriever.query() 检索代码块
      → MySQLSchemaIndexer.query() 检索表结构
    → LLM.chat(system+context+history+user)

---

## 四、最新变更日志

### 2026-06-18 — v1.0.1 (稳定性+清理)

| 变更 | 级别 | 涉及文件 |
|------|------|---------|
| 全局记忆注入所有 Agent | P0 | `coordinator.py`, `neuroscience_agent.py` |
| 统一短期消息管理 + token 截断 | P0 | `neuroscience_agent.py`, `base_agent.py` |
| 指数退避重试装饰器 | P1 | **新建** `utils/retry.py`, 应用至 4 个模块 |
| 统一日志（替换 `logging.getLogger`） | P1 | 6 个模块修复 |
| 配置外部化 + 启动验证 | P1 | `config.py`, **新建** `.env.example` |
| 删除死代码 | P2 | 删除 9 个文件 + 3 个目录 |
| 测试框架 | P3 | **新建** `tests/` 目录，4 个测试文件 |
| 更新架构文档 | P3 | `docs/architecture.md` |
    → MemoryStore.save() 保存
  → 返回结果给前端
```

---

## 配置说明

所有配置通过 `src/utils/config.py` (pydantic-settings) 管理，默认值可在 `.env` 文件中覆盖。

参考 `.env.example` 获取完整配置项列表。

关键配置：
| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥（必需） | "" |
| `DB_PASSWORD` | MySQL 密码（建议配置） | "" |
| `LLM_MODEL` | 模型名称 | deepseek-chat |
| `TEMPERATURE` | 生成温度 | 0.1 |
| `CHROMA_PERSIST_DIR` | Chroma 持久化目录 | data/chroma |

---

## 测试

```bash
# 安装测试依赖
pip install pytest pytest-mock

# 运行全部测试
pytest tests/ -v

# 运行单个模块测试
pytest tests/test_retry.py -v
pytest tests/test_sql_executor.py -v
pytest tests/test_memory_store.py -v  # 需要安装 chromadb
pytest tests/test_coordinator.py -v
```

---

## 请求生命周期（示例）

```mermaid
sequenceDiagram
    participant User as 用户
    participant UI as Streamlit
    participant API as FastAPI
    participant Coord as Coordinator
    participant LLM as DeepSeek API
    participant Agent as NeuroscienceAgent
    participant DB as MySQL

    User->>UI: "connection 表有多少条记录？"
    UI->>API: POST /query
    API->>Coord: process_query(query)
    Coord->>Coord: memory_store.query() 检索记忆
    Coord->>LLM: detect_intent(query, tools)
    LLM-->>Coord: {name:"nl2sql", args:{query:...}}
    Coord->>Agent: execute(query, context)
    Agent->>LLM: chat(messages + history)
    LLM-->>Agent: "SELECT COUNT(*) FROM connection"
    Agent->>DB: SQLExecutor.execute(sql)
    DB-->>Agent: {rows:[[1048575]], total:1048575}
    Agent-->>Coord: {response:"表中共有 1,048,575 条记录"}
    Coord->>Coord: memory_store.save(query, response)
    Coord-->>API: {status:"success", response:"...", agent_used:"nl2sql"}
    API-->>UI: JSON 响应
    UI-->>User: 显示结果
```
