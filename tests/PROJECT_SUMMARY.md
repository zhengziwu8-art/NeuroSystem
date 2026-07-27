# NeuroSystem 项目完整总结

> 最后更新: 2026-07-01

---

## 一、项目定位

**NeuroSystem** 是一个基于 LLM 的神经科学 AI Agent 系统，能够通过自然语言与果蝇（FlyWire）连接组数据库交互，执行：
- 🗄️ **NL2SQL 查询** — 用自然语言查 MySQL 数据库
- 🔗 **FlyWire 连接组分析** — 查神经元上下游连接
- 🧬 **Brian2 仿真** — 运行神经元电生理仿真
- 📊 **代码架构分析** — 分析项目本身的代码结构
- 💬 **RAG 通用问答** — 基于检索增强的神经科学问答

---

## 二、AI Agent 完整链路

```mermaid
flowchart TD
    %% --- 入口层 ---
    U[("👤 用户")]
    UI["🖥️ Streamlit UI\nui/app.py"]
    API["🌐 FastAPI Server\nsrc/llm/api.py"]
    CLI["⌨️ main.py\n命令行入口"]

    %% --- 核心路由层 ---
    C["🔀 Coordinator v3\nsrc/agents/coordinator.py"]

    %% --- 子 Agent 层 ---
    NA["🧠 NeuroscienceAgent\nNL2SQL → 数据库"]
    FA["🔗 FlyWireAgent\nFlyWire API + 仿真"]
    AA["📐 AnalysisAgent\nAST 架构分析"]
    CA["💬 ChatAgent\n三源 RAG 问答"]

    %% --- 数据库层 ---
    DB[("🐬 MySQL\nflywire 数据库")]
    CHROMA[("📦 ChromaDB\n向量存储")]

    %% --- 服务层 ---
    LLM["🤖 DeepSeek API\nLLMClient"]
    SE["⚡ SQLExecutor\n执行 SELECT"]
    SR["🧬 SimulationRunner\nBrian2 exec"]
    FW["🌐 FlyWire Service\nCAVEclient"]
    PA["🔍 ProjectAnalyzer\nAST 分析"]

    %% --- RAG 检索层 ---
    CB["📚 ContextBuilder\n三源 RAG"]
    MS["💾 MemoryStore\n对话记忆"]
    CR["📝 CodeRetriever\n代码块检索"]
    MSI["🏛️ MySQLSchemaIndexer\n表结构索引"]
    RS["📋 RuleStore\n任务规则"]

    %% --- 工具定义层 ---
    TD["🛠️ Tool Definitions\nsrc/tools/definitions.py"]

    %% ====== 连接关系 ======

    %% 入口 → Coordinator
    U --> UI & CLI
    UI --> API
    API --> C
    CLI --> C

    %% Coordinator 内部流程
    C -->|"1. 加载记忆"| MS
    C -->|"2. detect_intent()"| LLM
    C -->|"3. Function Calling\n选择工具"| TD
    C -->|"4. 路由到 Agent"| NA & FA & AA & CA
    C -->|"5. 自省循环\n_is_unsatisfactory"| C

    %% NeuroscienceAgent 链路
    NA -->|"get_db_schema()"| DB
    NA -->|"LLM 生成 SQL"| LLM
    NA -->|"执行 SQL"| SE
    SE --> DB
    NA -->|"0 条结果 → 反省"| NA

    %% FlyWireAgent 链路
    FA -->|"CAVEclient 查询"| FW
    FA -->|"Brian2 仿真"| SR

    %% AnalysisAgent 链路
    AA -->|"AST 扫描"| PA

    %% ChatAgent RAG 链路
    CA --> CB
    CB --> MS
    CB --> CR
    CB --> MSI
    MSI --> DB
    CA -->|"增强 Prompt → LLM"| LLM

    %% 工具定义
    TD -->|"注册 5 个工具"| C

    %% Chroma 存储
    MS --> CHROMA
    CR --> CHROMA
    MSI --> CHROMA
    RS --> CHROMA

    %% 样式
    classDef core fill:#1a73e8,color:#fff,stroke:none;
    classDef agent fill:#34a853,color:#fff,stroke:none;
    classDef service fill:#ea4335,color:#fff,stroke:none;
    classDef storage fill:#fbbc04,color:#000,stroke:none;
    classDef entry fill:#9c27b0,color:#fff,stroke:none;

    class C core;
    class NA,FA,AA,CA agent;
    class LLM,SE,SR,FW,PA,CB,MS,CR,MSI,RS service;
    class DB,CHROMA storage;
    class UI,API,CLI entry;
```

---

## 三、核心模块职责

### 3.1 入口层

| 模块 | 文件 | 作用 |
|------|------|------|
| **Streamlit UI** | `ui/app.py` | 用户图形界面，通过 FastAPI 后端与 Coordinator 通信 |
| **FastAPI Server** | `src/llm/api.py` | REST API 入口，将 HTTP 请求转发给 Coordinator |
| **CLI** | `main.py` | 命令行入口，支持 `api` / `ui` / `analyze` / `index` 子命令；无参数时一键启动全部 |

### 3.2 路由层 — Coordinator（核心大脑）

| 文件 | `src/agents/coordinator.py` |
|------|---------------------------|
| **版本** | v3 — Function Calling 路由 |
| **核心流程** | 见上方 Mermaid 图 |
| **自省循环** | `_is_unsatisfactory()` 检查结果 → 不满意则注入反馈重试，最多 3 次 |
| **记忆注入** | 启动时从 `MemoryStore` 检索相关历史对话，注入 context |
| **规则植入** | `_seed_rules()` 启动时自动从 `docs/task_rules.md` 导入任务规则 |

### 3.3 Agent 层

| Agent | 文件 | 能力 | 当前质量 |
|-------|------|------|---------|
| **NeuroscienceAgent** | `src/agents/neuroscience_agent.py` | NL2SQL：自然语言 → SQL → 执行 → 格式化 | ✅ 72.2% |
| **FlyWireAgent** | `src/agents/flywire_agent.py` | 调用 CAVEclient 查神经元连接 + 运行 Brian2 仿真 | ⏳ 待评估 |
| **AnalysisAgent** | `src/agents/analysis_agent.py` | AST 扫描项目代码 → 生成架构报告（含缓存） | ✅ 可用 |
| **ChatAgent** | `src/agents/chat_agent.py` | 三源 RAG（对话记忆 + 代码块 + 数据库结构）→ LLM 问答 | ✅ 可用 |

### 3.4 服务层

| 服务 | 文件 | 作用 |
|------|------|------|
| **LLMClient** | `src/llm/client.py` | DeepSeek API 封装，支持 `generate()` / `chat()` / `detect_intent()`，带 retry 装饰器 |
| **SQLExecutor** | `src/services/sql_executor.py` | MySQL SELECT 执行器，含安全拦截（拒绝非 SELECT）、格式化输出 |
| **SimulationRunner** | `src/services/simulation_runner.py` | Brian2 仿真代码 exec 执行器，捕获 stdout/stderr |
| **FlyWire Service** | `src/services/flywire_service.py` | CAVEclient 封装，查询神经元上下游、生成 Neuroglancer 链接 |
| **Code Generator** | `src/services/code_generator.py` | Jinja2 模板引擎 → 生成 Brian2 仿真代码 |
| **Parameter Mapping** | `src/services/parameter_mapping.py` | 从数据库映射神经元参数到仿真模型 |
| **Visualization3D** | `src/services/visualization_3d.py` | Plotly 3D 可视化（神经元网格/突触/骨架/电路），CAVE 失败时回退演示模式 |
| **ProjectAnalyzer** | `src/analysis/arch_analyzer.py` | AST 扫描 → 模块依赖图、类清单、循环依赖检测 |
| **CodeIndexer** | `src/analysis/code_indexer.py` | 代码块分割 → Chroma 索引（供 ChatAgent 检索） |

### 3.5 检索与记忆层（RAG）

| 组件 | 文件 | 作用 |
|------|------|------|
| **ContextBuilder** | `src/retrieval/context_builder.py` | 三源检索协调器：对话记忆 + 代码块 + 数据库结构 |
| **MemoryStore** | `src/retrieval/memory_store.py` | Chroma 持久化对话记忆，支持 save() / query() |
| **CodeRetriever** | `src/retrieval/retriever.py` | 代码块语义检索 |
| **MySQLSchemaIndexer** | `src/retrieval/mysql_schema.py` | 数据库表结构 → Chroma 索引 |
| **RuleStore** | `src/retrieval/rule_store.py` | 任务规则存储与检索 |

### 3.6 数据库

| 数据库 | 存储位置 | 用途 |
|--------|---------|------|
| **MySQL** | `flywire` 数据库 | 主数据源：`connection`(105万条), `names`(14万), `neurons`(14万), `classification`(14万) |
| **ChromaDB** | `data/chroma/` | 向量数据库（5 个 collection）：`conversation_history`(425条), `task_rules`(35条), `brain_regions`(6条), `neuron_knowledge`(0), `neuroscience_papers`(0) |

### 3.7 工具与配置

| 模块 | 文件 | 作用 |
|------|------|------|
| **Tool Definitions** | `src/tools/definitions.py` | OpenAI Function Calling 格式的 5 个工具定义 |
| **DB Schema** | `src/tools/db_schema.py` | 获取 MySQL 表结构文本 |
| **Config** | `src/utils/config.py` | pydantic-settings 配置管理，支持 `.env` |
| **Logger** | `src/utils/logger.py` | RotatingFileHandler 统一日志 |
| **Retry** | `src/utils/retry.py` | 指数退避重试装饰器 |
| **Prompts** | `src/llm/prompts.py` | 各 Agent 的 System Prompt 模板（含 NL2SQL Schema 描述） |

---

## 四、Agent 链路交互协议

每个 Agent 的 `execute(task, context)` 统一返回格式：

```python
{
    "success": bool,        # 是否成功
    "response": str,        # 面向用户的回答文本
    "data": dict|None,      # 结构化数据（可选）
    "sql": str,             # (NeuroscienceAgent) 生成的 SQL
    "agent_used": str,      # (Coordinator) 实际使用的工具名
    "session_id": str,      # (Coordinator) 会话 ID
    "retry_count": int,     # (Coordinator) 自省重试次数
    "timestamp": float,     # (Coordinator) 时间戳
}
```

Coordinator 通过 `_is_unsatisfactory()` 评估结果质量，判定标准：
1. 显式失败（`success=False`）
2. 空回复或过短回复（<5字符）
3. 包含 NL2SQL 兜底消息（`-- NO_SQL` / `SQL_INVALID`）
4. 回复中包含报错/异常关键词
5. SQL 查询返回 0 条记录

---

## 五、当前评测基线

> 基于 18 条 ground-truth 查询对的 NL2SQL 准确率评测（2026-06-26）

| 类别 | 准确率 | 状态 | 说明 |
|------|--------|------|------|
| **count** (计数) | 3/3 (100%) | ✅ | 简单 COUNT 查询 |
| **enum** (枚举) | 3/3 (100%) | ✅ | DISTINCT 枚举 |
| **filter** (条件筛选) | 3/4 (75%) | ⚠️ | 脑区计数偶有偏差（数据漂移） |
| **join** (多表连接) | 0/3 (0%) | ❌ | **主要瓶颈**，LLM 对 JOIN 语义理解弱 |
| **aggregate** (聚合排序) | 2/3 (67%) | ❌ | GROUP BY/ORDER BY 部分失败 |
| **edge** (边界情况) | 1/2 (50%) | ❌ | 闲聊未能正确拒绝 |
| **总计** | **12/18 (67%)** | ⚠️ | 略有波动，join 类从 33% 降至 0% |

---

## 六、验证套件清单

### smoke/ — 冒烟测试（快速检查，不依赖外部服务）

| 文件 | 验证内容 |
|------|---------|
| `verify_imports.py` | 6 个核心模块导入完整性 |
| `verify_llm.py` | LLMClient 实例化及方法存在性 |
| `verify_simulation_runner.py` | 仿真代码 exec 框架 |
| `verify_visualization_3d.py` | 4 种 3D 可视化方法（演示模式）生成 HTML |

### integration/ — 集成测试（依赖真实 DeepSeek API + MySQL）

| 文件 | 验证内容 |
|------|---------|
| `verify_neuroscience_agent.py` | NL2SQL 全链路：Schema → SQL → 执行 → 回答 |
| `verify_coordinator.py` | Coordinator 初始化 + Agent 路由 + 自省循环 |
| `verify_coordinator_batch.py` | 批量测试器，从 `sample_queries.txt` 逐条提交（原 `batch_test.py`） |

### evaluation/ — 质量评测

| 文件 | 验证内容 |
|------|---------|
| `verify_nl2sql_accuracy.py` | NL2SQL 准确率（用 18 条 ground-truth 评估集） |
| `evaluation_set.py` | 18 条 ground-truth 查询对 |

### unit/ — 单元测试（pytest mock）

| 文件 | 验证内容 | 状态 |
|------|---------|------|
| `test_sql_executor.py` | SQL 执行器（reject/execute/format） | ✅ 5 个 |
| `test_memory_store.py` | MemoryStore save/query（Windows 临时文件清理问题） | ✅ 5 个（5 个 teardown 报错为权限问题） |
| `test_retry.py` | 指数退避重试装饰器 | ✅ 4 个 |
| `test_coordinator.py` | Coordinator 路由 + 自省循环（mock LLM） | ✅ 7 个 |

**pytest 总计：21 passed / 5 errors（errors 全为 Windows Chroma 临时文件清理 PermissionError，非测试逻辑失败）**

### 一键运行

```bash
python tests/run_all.py       # 依次运行所有 smoke + integration + evaluation + pytest
python tests/run_all.py --pytest-only  # 仅运行 pytest 单元测试
```

---

## 七、技术栈

```
┌─────────────────────────────────────────────────────────┐
│  NeuroSystem                                            │
├─────────────────────────────────────────────────────────┤
│  编程语言: Python 3.10+                                  │
│  LLM:      DeepSeek (deepseek-v4-flash), OpenAI 兼容接口 │
│  数据库:   MySQL 8.0 + ChromaDB (向量)                  │
│  前端:     Streamlit + FastAPI                          │
│  仿真:     Brian2 (通过 exec 执行)                      │
│  连接组:   CAVEclient (FlyWire FAFB Production)         │
│  配置:     pydantic-settings + .env                     │
│  日志:     RotatingFileHandler (src/utils/logger.py)    │
│  重试:     指数退避装饰器 (src/utils/retry.py)          │
│  包管理:   pip / requirements.txt                       │
│  环境:     Conda (Neurosystem)                          │
└─────────────────────────────────────────────────────────┘
```
