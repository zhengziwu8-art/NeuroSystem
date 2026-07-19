# NeuroSystem 开发者指南

> 面向开发者的完整项目逻辑框架文档  
> 最后更新: 2026-07-18

---

## 目录

1. [核心数据流与工作机制](#1-核心数据流与工作机制)
2. [项目总览](#2-项目总览)
3. [启动入口](#3-启动入口)
4. [完整请求生命周期](#4-完整请求生命周期)
5. [各链路详细通路](#5-各链路详细通路)
   - [5.1 NL2SQL 链路](#51-nl2sql-链路)
   - [5.2 CAVE/FlyWire 链路](#52-caveflywire-链路)
   - [5.3 Brian2 仿真链路](#53-brian2-仿真链路)
   - [5.4 3D 可视化链路](#54-3d-可视化链路)
   - [5.5 RAG 通用问答链路](#55-rag-通用问答链路)
6. [Coordinator 详解](#6-coordinator-详解)
7. [每个文件的职责与关键函数](#7-每个文件的职责与关键函数)
8. [提示词清单](#8-提示词清单)
9. [Session State 清单](#9-session-state-清单)
10. [与主流 AI 的差距分析](#10-与主流-ai-的差距分析)
11. [开发优先级建议](#11-开发优先级建议)

---

## 0. 行业术语表

> 本项目涉及的关键技术概念，按领域分组。带 ⭐ 的是最核心的概念。

### 0.1 LLM 与 AI 推理

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **LLM** ⭐ | Large Language Model，大语言模型。能理解和生成自然文本的深度学习模型 | `src/llm/client.py` — 封装 DeepSeek API 调用 |
| **DeepSeek** | 本项目使用的 LLM 服务商（deepseek-chat 模型），提供 OpenAI 兼容 API | `.env` 中配置 `DEEPSEEK_API_KEY` |
| **System Prompt** ⭐ | 系统级提示词，在对话开始时发给 LLM，定义其角色和行为规则 | `src/llm/prompts.py` — SQL 生成提示词；各 Agent execute() 中的 system message |
| **Function Calling** ⭐ | LLM 的能力：根据用户输入，从预定义的工具列表中选择一个并提取参数。不是 LLM 直接调用函数，而是 LLM 返回"我想用哪个工具+参数"，由代码去执行 | `src/tools/definitions.py` — 6 个工具的 JSON Schema；`coordinator.py` 中 `llm.detect_intent()` |
| **Token** | LLM 的计量单位。1 token ≈ 0.75 个中文词或 0.25 个英文词。每次调用按 token 数计费 | `base_agent.py` 中 `_truncate_history()` 做 token 预算控制 |
| **Temperature** | LLM 生成参数，控制输出的随机性。0.0 = 完全确定，1.0 = 高随机 | NL2SQL 用 `temperature=0.0`（确定性）；其他用默认值 |
| **Streaming / SSE** ⭐ | Server-Sent Events，服务器逐 token 推送生成结果，用户看到"打字机效果" | `src/llm/api.py` 中 `/query/stream` 端点已实现，前端未启用 |
| **Intent Detection / 意图识别** | LLM 判断用户想做什么（查数据/做仿真/看3D/闲聊） | `coordinator.py` 中 `llm.detect_intent(query, tools)` |

### 0.2 向量与检索

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **Embedding / 向量嵌入** ⭐ | 将文本（一句话、一段代码）转换为一串数字（向量），语义相近的文本向量距离也近 | `retriever.py` 中 `SentenceTransformer.encode(text)` |
| **sentence-transformers** ⭐ | 开源库，提供预训练的文本向量化模型 | `retriever.py` — 加载 `all-MiniLM-L6-v2` |
| **all-MiniLM-L6-v2** ⭐ | 轻量级向量模型（384 维），在语义搜索任务上效果优秀，适合本地部署 | `CodeRetriever._embedding_model_name` |
| **ChromaDB** ⭐ | 开源向量数据库，存储向量 + 原始文本，支持语义检索 | `memory_store.py`、`retriever.py`、`mysql_schema.py` 三处独立使用 |
| **RAG** ⭐ | Retrieval-Augmented Generation，检索增强生成。先检索相关文档，再把文档作为上下文送给 LLM 回答 | `context_builder.py` — 三段检索（记忆+代码+Schema）→ LLM |
| **Semantic Search / 语义搜索** | 基于含义而非关键词的搜索。"苹果好吃"和"fruit is tasty"语义相近但关键词不同 | `retriever.query()` — 用向量距离而非 LIKE/全文索引 |
| **AST / 抽象语法树** | 将代码解析为树状结构，可按函数/类为单位分块 | `code_indexer.py` 中用 `ast` 模块解析 Python 文件 |

### 0.3 Web 框架与网络

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **Streamlit** ⭐ | 纯 Python Web UI 框架。写 Python 脚本就能生成交互式界面，无需 HTML/CSS/JS | `ui/app.py` — 整个前端 |
| **FastAPI** ⭐ | Python 高性能 Web 框架，支持异步，自动生成 API 文档 | `src/llm/api.py` — 所有后端 HTTP 端点 |
| **Uvicorn** | Python ASGI 服务器，运行 FastAPI 应用 | `main.py` 中 `uvicorn.run(app, ...)` |
| **REST API** | HTTP 接口设计风格，用 GET/POST/PUT/DELETE 对应查/增/改/删 | `api.py` 中 `/query`、`/health`、`/settings` 等端点 |
| **CORS** | 跨域资源共享，允许浏览器访问不同域名的 API | `api.py` 中 `CORSMiddleware(allow_origins=["*"])` |
| **pydantic** | Python 数据验证库，定义数据结构并自动校验类型 | `src/schemas/models.py` — `QueryRequest`、`QueryResponse` |

### 0.4 神经科学相关

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **Connectomics / 连接组学** ⭐ | 研究大脑中所有神经元之间连接关系的学科 | 项目核心领域 |
| **FlyWire** ⭐ | 普林斯顿大学维护的果蝇全脑连接组在线平台，包含数千万条突触数据 | `flywire_service.py` 通过 CAVEclient 接入 |
| **CAVEclient** ⭐ | FlyWire 官方 Python SDK，用于程序化查询连接组数据 | `flywire_service.py` 中初始化 `CAVEclient("flywire_fafb_public")` |
| **Brian2** ⭐ | 计算神经科学领域的脉冲神经网络仿真框架 | `code_generator.py` 生成代码 → `simulation_runner.py` 子进程执行 |
| **SNN / 脉冲神经网络** | Spiking Neural Network，模拟生物神经元通过脉冲（spike）传递信息的计算模型 | Brian2 生成的仿真代码 |
| **LIF 模型** | Leaky Integrate-and-Fire，泄漏积分-发放模型，最简单的神经元模型 | Jinja2 模板中 `{% else %}` 分支 |
| **Izhikevich 模型** | 能模拟多种发放模式的神经元模型（常规、快速、簇状等） | Jinja2 模板中 `{% if model_type == 'izhikevich' %}` 分支 |
| **AdEx 模型** | Adaptive Exponential，自适应指数模型，能模拟更多生物特性 | Jinja2 模板中 `{% if model_type == 'adex' %}` 分支 |
| **Neuropil** | 果蝇大脑中的神经纤维网区域，突触发生的地方。如 AL（触角叶）、MB（蘑菇体）等 | MySQL 表 `neuropil` 字段，79 种可能值 |
| **Neurotransmitter / 递质** | 神经元间传递信号的化学物质（GABA、ACH、GLUT、多巴胺等） | `neurons.nt_type` 字段 |
| **Neuroglancer** | Google 开发的 3D 神经元形态在线查看器 | `flywire_service.get_neuroglancer_url()` |
| **Plotly** | 交互式图表库，支持 3D 渲染 | `visualization_3d.py` — 生成 3D HTML 文件 |

### 0.5 架构与工程

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **Agent** ⭐ | 一个独立的 AI 功能模块，接收任务→执行→返回结果 | `src/agents/` 下 4 个 Agent |
| **Coordinator** ⭐ | 路由调度中心，判断用哪个 Agent 处理用户请求 | `coordinator.py` |
| **Self-reflection / 自省循环** | Agent 执行完结果后自我检查质量，不满意则重试 | `coordinator._is_unsatisfactory()` + 重试循环 |
| **Singleton / 单例模式** | 全局只有一个实例，避免重复创建 | `get_llm_client()`、`get_sql_executor()`、`get_flywire_service()` |
| **Subprocess / 子进程** | 在独立进程中执行命令，避免阻塞主进程或产生线程冲突 | `simulation_runner.run()` — 用 `subprocess.run([python, file])` |
| **Thread Safety / 线程安全** | 多线程环境下数据不冲突 | `sql_executor.py` — 每次查询新建连接，不用全局连接 |
| **Jinja2** | Python 模板引擎，用 `{{ variable }}` 和 `{% if %}` 渲染文本 | `code_generator.py` — `BRIAN2_TEMPLATE` 渲染仿真代码 |
| **pydantic-settings** | 从 `.env` 文件读取配置的 Python 库 | `config.py` — 所有配置项 |
| **pymysql** | Python MySQL 驱动 | `sql_executor.py` — `pymysql.connect()` |
| **Matplotlib** | Python 经典绘图库，Brian2 默认用其输出图表 | Brian2 仿真代码中 `matplotlib.pyplot` |


## 1. 核心数据流与工作机制

> ⭐ 本节回答一个最关键的问题：**数据到底是怎么在 ChromaDB、LLM 和各个 Agent 之间流动的？**

### 1.1 LLM 调用的 3 种方式

项目中有且仅有 3 种 LLM 调用模式。理解这三种模式，就理解了整个系统的 AI 部分。

#### 模式 A：纯提示词调用（最简单）

```
输入：system_prompt + user_message
输出：LLM 生成的文本
```

**实际代码**（`neuroscience_agent.py`，用于生成 SQL）：

```python
messages = [
    {"role": "system", "content": "你是一个 SQL 专家..."},   # 只有提示词
    {"role": "user",   "content": "AL 脑区有多少突触？"}      # 用户问题
]
response = llm_client.chat(messages)
# → LLM 返回："SELECT COUNT(*) FROM connections_no_threshold WHERE neuropil LIKE 'AL%';"
```

**用途**：NL2SQL 生成、意图识别（Function Calling）、通用问答。

---

#### 模式 B：提示词 + ChromaDB 检索结果（RAG）

```
第一步：搜 ChromaDB ← 只挑最相关的 3-5 条
第二步：把挑出来的 3-5 条塞进提示词
第三步：发给 LLM
```

**实际代码**（`chat_agent.py`，用于 RAG 问答）：

```python
# 第一步：搜 ChromaDB，只取 3-5 条
extra_context = context_builder.build(task)
#  ↑ 内部调用 ChromaDB 的 query() 方法
#  ↑ 返回 3 段文本：
#    ["【相关历史讨论】\n用户问过...", 
#     "【相关代码片段】\nsql_executor.py: def execute():...",
#     "【相关数据库结构】\n表 connections_no_threshold 有字段..."]

# 第二步：把 3 段文本拼进 messages
messages = [
    {"role": "system", "content": system_prompt},
    {"role": "system", "content": "【相关历史讨论】\n用户问过..."},  # ← ChromaDB 结果
    {"role": "system", "content": "【相关代码片段】\nsql_executor.py: ..."},  # ← ChromaDB 结果
    {"role": "user",   "content": "项目的技术栈有哪些？"}
]

# 第三步：发给 LLM
response = llm_client.chat(messages)
# → LLM 看到的是：提示词 + 3 段相关文本 + 用户问题
# → 而不是整个 ChromaDB
```

**用途**：ChatAgent 的 RAG 回答。

---

#### 模式 C：工具执行结果 + LLM 包装

```
第一步：调服务层（MySQL / CAVE / Brian2）拿到原始数据
第二步：把原始数据塞给 LLM，让它用自然语言解释
```

**实际代码**（`flywire_agent.py`，`_nl_wrap` 方法）：

```python
def _nl_wrap(self, task: str, raw_data: str, system_hint: str = "") -> str:
    """用 LLM 将原始数据包装成自然语言回答。"""
    hint_text = f"\n{system_hint}" if system_hint else ""
    prompt = (
        f"用户问题：{task}\n\n"
        f"系统查询到以下结果：{hint_text}\n{raw_data}\n\n"
        f"请用自然语言回答用户，解释数据含义，语气专业、简洁。"
    )
    return self.llm_client.chat([
        {"role": "system", "content": "你是一位果蝇神经科学 AI 助手，用自然语言解释查询结果。"},
        {"role": "user", "content": prompt}
    ])
# → LLM 返回："该神经元共有 15 个上游连接伙伴..."
```

**用途**：所有 Agent 的自然语言包装（FlyWireAgent 的 7 个分支 + NeuroscienceAgent 的 SQL 结果）。

**⚠️ 注意：不要和下方的多步工具调用混淆。** 模式 C 是 Agent **内部**的单次 LLM 包装。多步工具调用是 Coordinator **外部**的循环——LLM 可以在多次迭代中反复调用不同工具，每次 Agent 内部的模式 C 只负责其中一步的结果包装。

---

### 1.2 ChromaDB 检索的完整流程

> **最大误解：ChromaDB 不会把整个库发给 LLM。** 每次只挑最相关的 3-5 条。

#### 存的时候

```python
# 以对话记忆为例（memory_store.py）
text = "用户: AL 脑区有多少突触？\nAI: 共 5847 条记录"
vector = sentence_transformer.encode(text)  # 文本 → [0.12, -0.34, 0.56, ...] 384个数字
chroma_collection.add(
    documents=[text],        # 原始文本
    embeddings=[vector],     # 向量（384 维）
    metadatas=[{"timestamp": "2026-07-18", "type": "chat"}],
    ids=["2026-07-18_chat"]
)
```

每次用户和 AI 对话，都会这样存一条。

#### 搜的时候

```python
# retriever.py
query = "AL 脑区数据"                    # 用户问题
query_vector = model.encode(query)        # 也转成 384 维向量
results = chroma_collection.query(
    query_embeddings=[query_vector],
    n_results=3                           # 只取最相关的 3 条！
)
# ChromaDB 内部：算 query_vector 和 所有文档向量的 余弦距离
# → 挑出最近的 3 条返回
# → 耗时：< 0.1 秒
```

#### 存 vs 搜 对比

```
                      ChromaDB 内部（持久化到磁盘）
    ┌─────────────────────────────────────────────────────────┐
    │  文档 1: "用户: AL脑区..."  → 向量 [0.12, -0.34, ...]  │
    │  文档 2: "用户: MB脑区..."  → 向量 [0.45, 0.12, ...]   │
    │  文档 3: "def execute():"   → 向量 [-0.23, 0.56, ...]  │
    │  文档 4: "系统架构介绍..."   → 向量 [0.78, -0.11, ...]  │
    │  ...（可能几千条）                                       │
    └─────────────────────────────────────────────────────────┘
                              ↑
                    用户搜 "突触数据"
                     → 算距离，挑最近的 3 条
                     → 只取这 3 条，发给 LLM
                     → 不是把整个库发给 LLM！
```

### 1.3 向量嵌入模型（sentence-transformers）的角色

**它不参与 LLM 调用，只参与 ChromaDB 检索。**

```
存的时候：文本 → all-MiniLM-L6-v2 → 384 维向量 → 存入 ChromaDB
搜的时候：问题 → all-MiniLM-L6-v2 → 384 维向量 → ChromaDB 算距离 → 挑最近的
发给 LLM：原始文本（不是向量）
```

### 1.4 当前的数据流向总图（多步工具调用）

```
用户说 "AL 脑区有多少突触？"
  │
  ├─> Coordinator 构建消息列表
  │     ├─> system prompt（多步调用的系统提示词）
  │     ├─> 历史对话（如有）
  │     └─> 用户问题
  │
  ├─> 多步循环（最多 5 步）
  │     │
  │     ├── Step 1 ──────────────────────────────────
  │     │  └─> LLM 决策（模式 A：纯提示词）          ← 1 次 LLM
  │     │       └─> 选择了 cave_query 工具
  │     │
  │     ├── Step 2 ──────────────────────────────────
  │     │  ├─> 执行 FlyWireAgent（CAVE 查询）
  │     │  └─> LLM 自然语言包装（模式 C）            ← 1 次 LLM
  │     │       └─> "AL 脑区共有 13,413 个突触..."
  │     │
  │     └── Step 3 ──────────────────────────────────
  │        └─> LLM 看到结果，直接总结回答              ← 0 次 LLM
  │             不需要再调工具
  │
  └─> 返回最终结果
       "根据 CAVE/FlyWire 的实时查询，AL 脑区（触角叶）共有 13,413 个突触..."

总共 2 次 LLM 调用（多步循环中）
ChromaDB 未参与此链路（NL2SQL 路径会涉及，但需要 MySQL 运行）
```

### 1.5 对比：ChatAgent 的数据流（用 ChromaDB）

```
用户说 "项目的技术栈有哪些？"
  │
  ├─> 多步循环
  │     └─> Step 1 ────────────────────────────────
  │        └─> LLM 决策                             ← 1 次 LLM
  │             └─> 不调工具，直接回答（chat 类型）
  │
  ├─> ChatAgent 构建 RAG 上下文
  │     ├─> 搜 ChromaDB(对话记忆)  → 3 条
  │     ├─> 搜 ChromaDB(代码块)    → 3 条
  │     └─> 搜 ChromaDB(Schema)    → 3 条（如有 DB 关键词）
  │
  ├─> 合并为 messages
  │     system + 9 条检索结果 + user_query
  │     总大小 ~2000 token
  │
  └─> LLM 调用（模式 B：提示词 + 检索结果）             ← 1 次 LLM
        └─> "NeuroSystem 使用了 Streamlit、FastAPI..."

总共 1 次 LLM 调用
ChromaDB 被检索了 3 次，但每次只取 3 条，共 9 条文本发给 LLM
```

### 1.6 关键结论

| 问题 | 答案 |
|------|------|
| 每次会把整个 ChromaDB 发给 LLM 吗？ | **不会。** 只搜出最相关的 3-5 条，拼进提示词 |
| ChromaDB 检索耗时多少？ | **< 0.1 秒**（本地向量距离计算） |
| 向量模型参与 LLM 调用吗？ | **不参与。** 只负责把文本转成向量供 ChromaDB 检索 |
| NL2SQL 为什么不用 ChromaDB？ | 因为 Schema 是硬编码在 prompt 里的 3000 字。**这正是需要改进的地方** |
| 改进后 NL2SQL 怎么用 ChromaDB？ | LLM 首次探索表结构 → 结果存 ChromaDB → 后续查询直接命中缓存，不再重复探索 |
| **多步工具调用改了什么？** | **Coordinator 改为循环：LLM 决策 → 执行 → 结果喂回 → LLM 再决策。最多 5 步。** |
| **模式 C 还准确吗？** | **准确，但注意范围。** 模式 C 是 Agent **内部**的单步包装。多步循环是 Coordinator **外部**的多步编排——两者是嵌套关系。 |
| 缓存会过期吗？ | **当前不会。** 需要手动清除。正式使用时应加版本号或时间戳判断 |


## 2. 项目总览

```
NeuroSystem/
│
├── main.py                          # 唯一入口：python main.py [api|ui|analyze|index]
├── .env                             # DeepSeek API Key + DB 密码
│
├── ui/                              # 前端层（Streamlit）
│   ├── app.py                       # Streamlit 主入口，路由到各组件
│   ├── components.py                # 所有 UI 组件（登录/聊天/侧边栏/设置/数据渲染）
│   ├── state.py                     # Session State 初始化与管理
│   ├── config.py                    # CSS 样式 + 常量（API_URL, EXAMPLES, 颜色变量）
│   ├── api_utils.py                 # HTTP 请求封装（/query, /settings, /health）
│   └── i18n.py                      # 中英文翻译字典（50+ key）
│
├── src/
│   ├── llm/                         # LLM 推理层
│   │   ├── api.py                   # FastAPI 网关（端口 8000，18 个端点）
│   │   ├── client.py                # DeepSeek API 客户端（generate/chat/detect_intent）
│   │   └── prompts.py               # NL2SQL System Prompt
│   │
│   ├── agents/                      # Agent 层（路由 + 执行）
│   │   ├── base_agent.py            # 抽象基类 + token 预算控制
│   │   ├── coordinator.py           # ⭐ 路由调度中心（意图识别 → 自省循环）
│   │   ├── neuroscience_agent.py    # NL2SQL Agent
│   │   ├── flywire_agent.py         # FlyWire Agent（连接/仿真/3D/CAVE）
│   │   ├── chat_agent.py            # RAG 聊天 Agent
│   │   └── analysis_agent.py        # （已停用）
│   │
│   ├── services/                    # 服务层
│   │   ├── sql_executor.py          # MySQL SELECT 执行器
│   │   ├── flywire_service.py       # CAVEclient 封装（连接/通路/递质）
│   │   ├── simulation_runner.py     # Brian2 子进程执行
│   │   ├── code_generator.py        # Brian2 代码生成（Jinja2 模板）
│   │   ├── parameter_mapping.py     # 突触数量→仿真权重映射
│   │   └── visualization_3d.py      # Plotly 3D 渲染
│   │
│   ├── tools/                       # Function Calling 工具定义
│   │   ├── definitions.py           # 6 个工具的 JSON Schema
│   │   └── db_schema.py             # MySQL 表结构获取
│   │
│   ├── retrieval/                   # RAG 检索层
│   │   ├── context_builder.py       # 三源 RAG 编排（对话 + 代码 + Schema）
│   │   ├── retriever.py             # 代码块语义检索（ChromaDB）
│   │   ├── memory_store.py          # 对话记忆存储（ChromaDB）
│   │   ├── rule_store.py            # 业务规则库
│   │   └── mysql_schema.py          # MySQL Schema 向量索引
│   │
│   ├── analysis/                    # （已停用）
│   ├── schemas/models.py            # Pydantic 数据模型
│   └── utils/                       # 工具
│       ├── config.py                # 全局配置（pydantic-settings → .env）
│       ├── logger.py                # 统一日志（GBK 兼容）
│       ├── auth.py                  # 登录/注册/Token
│       ├── persistence.py           # 会话持久化 JSON
│       └── retry.py                 # 指数退避重试装饰器
│
├── data/                            # 运行时数据
│   ├── chroma/                      # ChromaDB 持久化
│   └── output/                      # 仿真代码 + 3D HTML 输出
│
├── tests/                           # 测试
│   ├── smoke/
│   ├── integration/
│   ├── evaluation/
│   └── unit/
│
└── docs/                            # 文档
    ├── architecture.md
    ├── task_rules.md
    └── developer_guide.md           # ← 你在这里
```

---

## 3. 启动入口

### `main.py`

| 命令 | 效果 | 端口 |
|------|------|------|
| `python main.py` | 同时启动 API 后端 + Streamlit 前端 | 8000 + 8501 |
| `python main.py api` | 仅启动 FastAPI 后端 | 8000 |
| `python main.py ui` | 仅启动 Streamlit 前端 | 8501 |
| `python main.py index` | 重建 ChromaDB 代码索引 | - |

启动时序：
1. `run_api_server()` → uvicorn 启动 FastAPI（`src/llm/api.py` 中的 `app` 对象）
2. `run_streamlit_ui()` → subprocess 启动 `streamlit run ui/app.py`

---

## 4. 完整请求生命周期

```
用户浏览器
  │
  ├─ ① 输入问题到 st.chat_input
  │    ↓
  ├─ ui/app.py: main()
  │    ↓ conv["messages"].append(user_msg)
  │    ↓ st.session_state._awaiting_response = True
  │    ↓ st.rerun()
  │
  ├─ ui/components.py: render_chat_tab()
  │    ↓ _awaiting_response 触发
  │    ↓ 取最后一条 user msg
  │    ↓ 读 st.session_state.data_source
  │
  ├─ ui/api_utils.py: api_post_query()
  │    ↓ POST http://127.0.0.1:8000/query
  │    ↓ payload: {query, session_id, source, mysql_table}
  │
  ├─ src/llm/api.py: process_query()
  │    ↓ 解析 QueryRequest
  │    ↓ ThreadPoolExecutor → coordinator.process_query()
  │
  ├─ src/agents/coordinator.py: process_query()      ← 核心路由
  │    │
  │    ├─ ① 加载对话记忆（MemoryStore.query）
  │    ├─ ② 注入数据源提示到 query 中
  │    ├─ ③ LLM detect_intent() → 选工具          ← 1次LLM
  │    ├─ ④ _run_agent_once() → 对应 Agent
  │    ├─ ⑤ 自省循环（最多 3 次）
  │    │     ├─ _is_unsatisfactory() 规则检查
  │    │     └─ 不满意 → context["_retry_feedback"] → 重试
  │    └─ ⑥ 保存对话记忆（MemoryStore.save）
  │
  ├─ src/agents/xxx_agent.py: execute()
  │    │
  │    ├─ 调用对应服务层
  │    ├─ LLM 自然语言包装（新增）                  ← +1次LLM
  │    └─ 返回 {success, response, data}
  │
  └─ 响应层层返回
       api.py → api_utils.py → components.py → 用户看到回答
```

---

## 5. 各链路详细通路

### 5.1 NL2SQL 链路

**路由判断**：LLM 选择 `nl2sql` 工具

**LLM 调用次数**：2~4 次

```
用户: "AL 脑区有多少突触？"
  │
  ├─ coordinator: detect_intent → "nl2sql"
  │
  ├─ neuroscience_agent.execute()
  │    │
  │    ├─ _process_nl_to_sql()
  │    │     ├─ get_db_schema(tables)            ← 查 MySQL 表结构
  │    │     ├─ 构建 get_sql_system_prompt()      ← 含 2200 万行 Schema 描述
  │    │     ├─ llm_client.chat(SQL prompt)       ← 1次LLM: 生成 SQL
  │    │     ├─ _extract_sql()                    ← 正则提取纯 SQL
  │    │     └─ 返回 SQL 或 SQL_INVALID/SQL_UNSUPPORTED
  │    │
  │    ├─ sql_executor.execute(sql)              ← 执行 SQL
  │    │     ├─ pymysql.connect()                 ← 每次新建连接（防线程冲突）
  │    │     ├─ cursor.execute(SELECT)            ← 仅允许 SELECT
  │    │     ├─ 返回 {success, rows, total, columns}
  │    │     └─ connection.close()
  │    │
  │    ├─ 如果 total==0 → _reflect_and_retry()
  │    │     ├─ LLM 生成诊断 SQL                  ← +1次LLM
  │    │     ├─ 执行诊断 SQL
  │    │     ├─ LLM 生成修正 SQL                  ← +1次LLM
  │    │     └─ 重新执行
  │    │
  │    └─ LLM 自然语言包装（新增）                ← +1次LLM
  │          prompt: "用户问题：{task}\n查询结果：{formatted}\n请用自然语言回答"
  │          response: NL 回答 + <details>SQL</details>
```

**使用的提示词**（`src/llm/prompts.py` 中的 `get_sql_system_prompt`）：

```
你是一个 SQL 专家，需要根据以下数据库结构将用户问题转换为一条 SELECT 语句。

【数据库表结构及关联关系】
1. 表名：connections_no_threshold （全覆盖连接表，2200万行）
   - pre_root_id: 突触前神经元ID
   - post_root_id: 突触后神经元ID
   - neuropil: 突触发生的神经纤维网区域
   - syn_count: 突触数量
   ...

【核心规则】
1. 脑区匹配强制使用 LIKE 前缀
2. 递质筛选必须使用 neurons.nt_type
3. 跨脑区通路查询通过 names.group 实现
...

用户问题：{user_input}
```

### 5.2 CAVE/FlyWire 链路

**路由判断**：LLM 选择 `cave_query` / `flywire_query` 工具

**LLM 调用次数**：2 次（意图识别 + 自然语言包装）

```
用户: "找出发射 GABA 的神经元"
  │
  ├─ coordinator: detect_intent → "cave_query"
  │
  ├─ flywire_agent.execute()
  │    │
  │    ├─ 关键字匹配 → _handle_cave_query()
  │    │     ├─ 检测查询类型（通路/递质/分类/脑区分布）
  │    │     ├─ flywire_service.get_pathway_stats()  ← CAVE API 实时
  │    │     ├─ 或 flywire_service.get_neurotransmitter_distribution()
  │    │     ├─ 或 flywire_service.get_neuron_classification()
  │    │     └─ 返回原始文本结果
  │    │
  │    └─ _nl_wrap(task, raw_data)                  ← +1次LLM
  │          prompt: "用户问题：{task}\n查询结果：{raw_data}\n请用自然语言回答"
```

**CAVE 查询类型**：
| 用户输入关键词 | 调用的 CAVE 方法 | 返回数据 |
|--------------|-----------------|---------|
| "通路"、"XX到XX" | `get_pathway_stats(from, to)` | 通路强度、突触数量 |
| "递质"、"GABA" | `get_neurotransmitter_distribution(region)` | 各递质类型的占比 |
| "分类"、"sensory" | `get_neuron_classification(region)` | 神经元类型统计 |
| "突触"、"脑区" | `get_synapse_distribution(region)` | 突触分布数据 |

### 5.3 Brian2 仿真链路

**路由判断**：LLM 选择 `run_simulation` 工具

**LLM 调用次数**：2 次（意图识别 + 自然语言包装）

```
用户: "仿真 720575940613865000"
  │
  ├─ coordinator: detect_intent → "run_simulation"
  │    ├─ 从 args 提取 neuron_id, model_type
  │    └─ enhanced_query = "仿真 720575940613865000 模型 lif"
  │
  ├─ flywire_agent.execute()
  │    │
  │    ├─ 提取 neuron_id + model_type
  │    ├─ flywire_service.get_upstream_partners()   ← CAVE API
  │    ├─ flywire_service.get_downstream_partners()  ← CAVE API
  │    │
  │    ├─ code_generator.generate_from_circuit_data()
  │    │     ├─ parameter_mapper.map_connections()  ← 突触数→权重
  │    │     ├─ Jinja2 template.render(model_type=, neurons=, connections=)
  │    │     │     ├─ model_type=='lif'  → LIF 方程
  │    │     │     ├─ model_type=='izhikevich' → Izhikevich 方程
  │    │     │     └─ model_type=='adex' → AdEx 方程
  │    │     └─ 返回完整 Python 代码字符串
  │    │
  │    ├─ simulation_runner.run(code)
  │    │     ├─ 写入临时文件 data/output/simulation_*.py
  │    │     ├─ subprocess.run([python, filepath])  ← 子进程避免线程冲突
  │    │     ├─ timeout=60s
  │    │     └─ 返回 {success, stdout, stderr}
  │    │
  │    └─ _nl_wrap(task, raw_data)                  ← +1次LLM
```

**Jinja2 模板关键部分**（`BRIAN2_TEMPLATE`）：

```
{% if model_type == 'izhikevich' %}
dv/dt = (0.04*v*v + 5*v + 140 - u + I) / ms : 1
du/dt = a * (b*v - u) / ms : 1
{% elif model_type == 'adex' %}
dv/dt = (v_rest - v + delta_T * exp((v - v_threshold) / delta_T) + I) / tau : volt
dw/dt = (a * (v - v_rest) - w) / tau_w : volt
{% else %}
dv/dt = (v_rest - v + I) / tau : volt
{% endif %}
```

### 5.4 3D 可视化链路

**路由判断**：LLM 选择 `visualize_neuron` 工具

**LLM 调用次数**：2 次（意图识别 + 自然语言包装）

```
用户: "可视化 720575940613865000"
  │
  ├─ coordinator: detect_intent → "visualize_neuron"
  │
  ├─ flywire_agent.execute()
  │    │
  │    ├─ visualize_neuron_3d_best(neuron_id, mode='auto')
  │    │     ├─ 尝试 enhanced 模式（真实 CAVE 坐标 + MySQL 连接）
  │    │     ├─ 回退 webgl 模式
  │    │     └─ 回退 demo 模式（随机点云）
  │    │
  │    ├─ 返回 {status, html_path, neuron_count, connection_count}
  │    │
  │    └─ _nl_wrap(task, "已生成 3D 可视化...")      ← +1次LLM
```

### 5.5 RAG 通用问答链路

**路由判断**：LLM 选择 `chat` 工具（默认 fallback）

**LLM 调用次数**：2 次（意图识别 + RAG 回答）

```
用户: "项目的技术栈有哪些？"
  │
  ├─ coordinator: detect_intent → "chat"
  │
  ├─ chat_agent.execute()
  │    │
  │    ├─ context_builder.build(task)
  │    │     ├─ MemoryStore.query(task)          ← Chroma: 对话记忆
  │    │     ├─ CodeRetriever.query(task)         ← Chroma: AST 代码块
  │    │     └─ MySQLSchemaIndexer.query(task)    ← Chroma: 表结构（仅含 DB 关键词时）
  │    │
  │    ├─ 合并 system_prompt + extra_context + history + user_msg
  │    │
  │    └─ llm_client.chat(full_messages)          ← +1次LLM: 生成回答
```

---

## 6. Coordinator 详解

> Coordinator 是**整个后端的大脑**——它接收请求、判断意图、分派 Agent、检查结果、保存记忆。

### 6.1 位置与角色

| 项目 | 内容 |
|------|------|
| 文件 | `src/agents/coordinator.py` |
| 调用方 | `src/llm/api.py`（FastAPI 端点 `/query`） |
| 被调方 | 4 个 Agent（NeuroscienceAgent / FlyWireAgent / ChatAgent） |
| 核心方法 | `process_query()` — 完整处理一个用户查询 |

### 6.2 `process_query()` 完整执行流程

```
process_query(query, session_id, context, source, mysql_table, mode)
  │
  ├── ① 加载对话记忆
  │     └── MemoryStore.query(query, k=3)          ← 搜 ChromaDB 取 3 条历史
  │
  ├── ② 注入数据源提示（2026-07-18 新增）
  │     └── 如果 source 不是 auto，在 query 末尾加 "【使用MySQL】" 等提示
  │
  ├── ③ LLM 意图识别（核心）
  │     ├── source=auto → llm.detect_intent()      ← 1 次 LLM，Function Calling
  │     └── 返回 {tool_name, arguments}
  │
  ├── ④ _run_agent_once() 执行 Agent
  │     ├── tool_name → 映射到 Agent 类
  │     ├── 参数增强（如仿真→提取 neuron_id）
  │     └── agent.execute(enhanced_query, context)  ← 实际干活
  │
  ├── ⑤ 自省循环（最多 3 次）
  │     ├── _is_unsatisfactory(result)             ← 规则判断（无 LLM）
  │     ├── 不满意 → context["_retry_feedback"] = 原因
  │     └── 重试 → 回到步骤 ④
  │
  └── ⑥ 保存对话记忆
        └── MemoryStore.save(query, response)      ← 存入 ChromaDB
```

### 6.3 关键函数详解

| 函数 | 参数 | 返回值 | 逻辑 |
|------|------|--------|------|
| `process_query()` | query, session_id, context, source, mysql_table, mode | `{status, response, ...}` | 见上方流程图 |
| `_run_agent_once()` | agent, tool_name, query, context, args | Agent 返回的 dict | 根据 tool_name 增强 query，再调 agent.execute() |
| `_is_unsatisfactory()` | result, query | None（满意）或 str（不满原因） | 纯规则判断：空回复、含错误、0 条记录 |
| `_get_agent()` | name（nl2sql/flywire/chat） | Agent 实例 | 延迟初始化 |

### 6.4 路由映射表

```
LLM detect_intent 返回的工具名       →  映射到的 Agent
nl2sql                              →  NeuroscienceAgent
flywire_query / run_simulation      →  FlyWireAgent
cave_query / visualize_neuron       →  FlyWireAgent
chat                                →  ChatAgent
```

### 6.5 自省检查优先级

1. `result.success == False` → 不满意
2. response 长度 < 5 → 不满意
3. 含 NL2SQL 兜底关键词 → 不满意
4. 含 `报错`/`失败`/`exception` → 不满意
5. 含 `"共 0 条记录"` → 不满意
6. 以上都不满足 → 满意 ✅


## 7. 每个文件的职责与关键函数

### 7.1 前端层 (`ui/`)

#### `ui/app.py`
| 函数 | 职责 | 关键逻辑 |
|------|------|---------|
| `main()` | Streamlit 主循环 | 渲染登录 → 侧边栏 → 聊天输入 → 3 个 Tab → 持久化保存 |

#### `ui/components.py`
| 函数 | 职责 | 关键逻辑 |
|------|------|---------|
| `render_login_page()` | 登录/注册界面 | 调用 `auth.login()` / `auth.register()` |
| `render_sidebar()` | 侧边栏 | 语言切换、新建对话、历史列表、数据源选择、后端状态 |
| `render_chat_tab()` | 聊天主界面 | 消息气泡渲染、_awaiting_response 处理、示例问题 |
| `process_query()` | 发送查询 | 组装参数 → `api_post_query()` → 追加 assistant 消息 |
| `render_data()` | 数据渲染 | 表格/JSON/代码/3D HTML 按类型渲染 |

#### `ui/state.py`
| 函数 | 职责 | 关键逻辑 |
|------|------|---------|
| `init_state()` | 初始化所有 session_state | data_source, pending_query, _ui_lang, conversations, user 等 |
| `make_conversation()` | 创建新对话 | id=uuid, messages=[], title="新对话", created_at |
| `get_current_conversation()` | 获取当前对话 | 按 current_conversation_id 查找 |

#### `ui/api_utils.py`
| 函数 | 职责 |
|------|------|
| `api_get_health()` | GET /health |
| `api_get_settings()` | GET /settings |
| `api_update_settings(data)` | POST /settings |
| `api_post_query(query, session_id, source, mysql_table)` | POST /query（核心） |
| `api_post_query_stream(query, session_id, callback)` | GET /query/stream（SSE，当前未使用） |

#### `ui/config.py`
| 常量 | 值 |
|------|-----|
| `API_URL` | `http://127.0.0.1:8000` |
| `EXAMPLES` | 5 条示例问题 |
| `CSS` | 完整的 Streamlit 样式覆盖（深色侧边栏、聊天气泡、按钮等） |

#### `ui/i18n.py`
| 结构 | 说明 |
|------|------|
| `_t = {"zh": {...}, "en": {...}}` | 50+ 条翻译键值对 |
| `_(key)` | 根据 `st.session_state._ui_lang` 获取翻译 |

### 7.2 后端层 (`src/`)

#### `src/llm/api.py`
| 端点 | 方法 | 职责 |
|------|------|------|
| `/` | GET | 返回 {name, version, status} |
| `/health` | GET | 健康检查 + Agent 状态 |
| `/query` | POST | **核心**：接收用户查询，转 Coordinator 处理 |
| `/query/stream` | GET | SSE 流式（已实现但前端未启用） |
| `/settings` | GET/POST | 读取/更新配置 |
| `/reindex` | POST | 重建 ChromaDB 索引 |
| `/session/{id}` | GET | 获取历史对话 |
| `/visualize/{filename}` | GET | 读取 3D HTML 文件 |

| 关键函数 | 职责 |
|---------|------|
| `_get_coordinator()` | 延迟初始化 Coordinator |
| `_get_viz_service()` | 延迟初始化 Visualization3DService |
| `process_query()` | 异步包装 Coordinator.process_query()，支持超时 |

#### `src/llm/client.py`
| 方法 | 参数 | 职责 | LLM 调用 |
|------|------|------|---------|
| `generate(prompt)` | system + user 字符串 | 单轮生成 | 1 次 |
| `generate_stream(prompt)` | system + user，yield tokens | 流式生成 | 1 次（流式） |
| `chat(messages)` | [{role, content}] | 多轮对话 | 1 次 |
| `detect_intent(query, tools)` | query + 工具定义列表 | Function Calling 意图识别 | 1 次 |

**关键设计**：
- 单例模式：`get_llm_client()` 检查 settings 版本号，配置变化时重建
- 超时兜底：`timeout = max(api_timeout, 120)` 确保不卡死
- 自动重试：网络错误时重试 3 次（指数退避）

#### `src/agents/coordinator.py`
| 方法 | 职责 | 关键逻辑 |
|------|------|---------|
| `process_query(query, session_id, context, source, mysql_table, mode)` | **核心入口** | 见第 3 节生命周期 |
| `_run_agent_once(agent, tool_name, query, context, args)` | 单次 Agent 执行 | 根据 tool_name 增强参数 |
| `_is_unsatisfactory(result, query)` | 自省检查 | 规则判断（无 LLM） |
| `_get_agent(name)` | 延迟初始化 Agent | nl2sql→NeuroscienceAgent, flywire→FlyWireAgent, else→ChatAgent |
| `_seed_rules()` | 启动时导入规则 | 解析 docs/task_rules.md → ChromaDB |

**自省检查规则**：
1. `result.success == False` → 不满意
2. response 长度 < 5 → 不满意
3. 包含 NL2SQL fallback 关键词 → 不满意
4. 包含 报错/失败/exception → 不满意
5. "共 0 条记录" → 不满意（尝试修正）
6. 以上都不满足 → 满意

#### `src/agents/neuroscience_agent.py`
| 方法 | 职责 | 调用链 |
|------|------|--------|
| `execute(task, context)` | 主入口 | `_process_nl_to_sql()` → 执行 → `_reflect_and_retry()` → NL wrap |
| `_process_nl_to_sql(user_input, context)` | 自然语言→SQL | get_db_schema → get_sql_system_prompt → LLM.chat → _extract_sql |
| `_reflect_and_retry(user_input, original_sql, executor)` | 空结果反思 | 3 步：诊断 SQL → 执行 → 修正 SQL |
| `_extract_sql(text)` | 从 LLM 回复提取 SQL | 正则匹配 ```sql...``` 或纯 SQL 语句 |

#### `src/agents/flywire_agent.py`
| 方法 | 职责 | 调用链 |
|------|------|--------|
| `execute(task, context)` | 主入口 | 关键字匹配 → 各分支 → `_nl_wrap()` |
| `_handle_cave_query(task)` | CAVE 通用查询 | 通路/递质/分类/脑区分布 |
| `_nl_wrap(task, raw_data, system_hint)` | LLM 自然语言包装 | LLM.chat(system + user prompt) |
| `_extract_id(text)` | 提取神经元 ID | 正则 `\d{15,}` |

**响应分支**（优先级从高到低）：
1. CAVE 关键词匹配 → `_handle_cave_query`
2. 3D/可视化 → `visualize_neuron_3d_best`
3. neuroglancer → `get_neuroglancer_url`
4. 下游 → `get_downstream_partners`
5. 上游 → `get_upstream_partners`
6. 仿真 → `code_generator` + `simulation_runner`
7. fallback → `get_neuron_info`

#### `src/agents/chat_agent.py`
| 方法 | 职责 | 调用链 |
|------|------|--------|
| `execute(task, context)` | 主入口 | ContextBuilder.build → LLM.chat |

#### `src/services/sql_executor.py`
| 方法 | 职责 | 关键设计 |
|------|------|---------|
| `execute(sql, max_rows)` | 执行 SELECT | 每次新建 pymysql.connect()（线程安全） |
| `format_as_text(result)` | 结果格式化 | 转为可读文本 |

#### `src/services/code_generator.py`
| 方法 | 职责 |
|------|------|
| `generate_code(config, model_type, ...)` | 渲染 Jinja2 模板 |
| `generate_from_circuit_data(circuit_data, ...)` | 从环路数据生成 |
| `save_code(code, filepath)` | 保存到文件 |

---

## 8. 提示词清单

### 8.1 `src/llm/prompts.py`

| 提示词 | 用于 | 长度 |
|--------|------|------|
| `SYSTEM_PROMPT_BASE` | 所有 Agent 基础身份 | ~50 chars |
| `get_sql_system_prompt()` | NL2SQL Agent SQL 生成 | ~3000 chars（含完整 Schema） |
| `get_chat_system_prompt()` | ChatAgent RAG 回答 | ~800 chars |

### 8.2 `src/agents/neuroscience_agent.py`

| 提示词 | 位置 | 内容 |
|--------|------|------|
| SQL 生成 | `_process_nl_to_sql()` | `get_sql_system_prompt(user_input, mysql_table)` |
| 反思-诊断 | `_reflect_and_retry()` Step 1 | "你是一个 SQL 诊断专家。以下查询返回了 0 条结果..." |
| 反思-修正 | `_reflect_and_retry()` Step 3 | "请根据诊断结果，生成一条修正后的 SELECT 语句..." |
| NL 包装 | execute() 末尾 | "你是一位果蝇神经科学 AI 助手，用自然语言解释数据库查询结果。" |

### 8.3 `src/agents/flywire_agent.py`

| 提示词 | 位置 | 内容 |
|--------|------|------|
| NL 包装 | `_nl_wrap()` | "你是一位果蝇神经科学 AI 助手，用自然语言解释查询结果。" |

### 8.4 `src/agents/chat_agent.py`

| 提示词 | 位置 | 内容 |
|--------|------|------|
| System Prompt | execute() | `settings.SYSTEM_PROMPT` + 规则库检索结果 |
| RAG 上下文 | ContextBuilder.build() | 三段：历史讨论 + 代码片段 + 数据库结构 |
| 防幻觉指令 | ContextBuilder.build() 末尾 | "请根据提供的对话历史、代码片段和数据库结构回答..." |

---

## 9. Session State 清单

`st.session_state` 中所有的状态变量：

| Key | 类型 | 默认值 | 用途 | 设置位置 |
|-----|------|--------|------|---------|
| `user` | str/None | None | 当前登录用户名 | `render_login_page()` |
| `session_token` | str | "" | 登录 Token | `render_login_page()` |
| `conversations` | list | [] | 所有对话列表 | `init_state()` |
| `current_conversation_id` | str | uuid | 当前对话 ID | `init_state()` |
| `data_source` | str | "auto" | 数据源选择（auto/mysql/cave） | 侧边栏 radio |
| `mysql_table` | str | "new" | MySQL 表选择（new/old） | 侧边栏 radio |
| `_ui_lang` | str | "zh" | 界面语言（zh/en） | 侧边栏按钮 |
| `pending_query` | str/None | None | 待处理的示例问题 | 示例按钮点击 |
| `_awaiting_response` | bool | False | 是否等待 AI 响应 | `app.py` 输入后 |
| `_stop_requested` | bool | False | 是否请求停止生成 | 停止按钮 |
| `conversations_loaded` | bool | False | 是否已加载持久化对话 | `app.py` |

---

## 10. 与主流 AI 的差距分析

### 10.1 已具备的能力（对标主流 AI）

| 能力 | 当前状态 |
|------|---------|
| 多轮对话 | ✅ 有（对话历史 + MemoryStore） |
| 意图识别 | ✅ 有（LLM Function Calling） |
| 多工具调用 | ✅ 有（6 个工具定义） |
| RAG 检索 | ✅ 有（三源检索） |
| 自然语言输出 | ✅ **本轮新增**（所有 Agent 都有 NL 包装） |
| 中英文切换 | ✅ 有（i18n + 侧边栏按钮） |

### 10.2 与主流 AI 的核心差距

| # | 差距 | 当前状态 | 主流 AI 的做法 | 影响程度 |
|---|------|---------|--------------|---------|
| 1 | **流式输出未启用** | SSE 端点已实现，前端未使用 | ChatGPT 逐 token 显示 | ⭐⭐⭐ |
| 2 | **无多步工具调用** | LLM 只调 1 个工具就返回 | Agent 可连续调用多个工具（如先查 DB，再用结果调 API） | ⭐⭐⭐ |
| 3 | **无对话窗口管理** | 无限累积消息，无滑动窗口 | 自动丢弃最早消息，保留 token 预算内的上下文 | ⭐⭐⭐ |
| 4 | **无错误回退机制** | DeepSeek 挂了整个系统不可用 | 主模型失败 → 自动切换到备用模型 | ⭐⭐⭐ |
| 5 | **无用户反馈采集** | 无法点赞/点踩 | 每条回复可 thumbs up/down，用于改进 | ⭐⭐ |
| 6 | **无成本/用量控制** | 无调用次数/费用统计 | 显示每次对话消耗的 token 数和预估费用 | ⭐⭐ |
| 7 | **无监控追踪** | 无 LLM 调用日志详情 | 每条 LLM 调用的 prompt、response、latency 可追溯 | ⭐⭐ |
| 8 | **无缓存层** | 相同问题重复调 LLM | 相似问法命中缓存，秒回 | ⭐⭐ |
| 9 | **无 LLM 参数 UI** | temperature、top_p 等只能改配置文件 | 用户可在设置面板调整 | ⭐ |
| 10 | **无 Prompt 版本管理** | 提示词改在代码里，无历史 | 每次 prompt 变更自动记录版本 | ⭐ |
| 11 | **无多模态** | 只能处理文本 | ChatGPT 可看图、传文件 | ⭐ |
| 12 | **无权限分级** | 只有登录/未登录 | 管理员/普通用户/只读用户等角色 | ⭐ |

---

## 11. 开发优先级建议

### 11.1 🔴 P0 — 必须优先开发（影响核心体验）

| 优先级 | 改进项 | 预计工作量 | 说明 |
|--------|--------|-----------|------|
| **P0** | **启用流式输出** | 1-2 天 | SSE 后端已做好，只需前端对接。体验提升最大的单项 |
| **P0** | **对话窗口管理** | 1 天 | 在 `base_agent._truncate_history()` 基础上加滑动窗口，设置硬上限（如 4000 tokens） |
| **P0** | **多步工具调用** | 3-5 天 | 当前 LLM 只能选一个工具。改为：LLM 返回 → 执行 → 结果喂回 LLM → LLM 决定下一步 |

### 11.2 🟡 P1 — 建议开发（提升鲁棒性）

| 优先级 | 改进项 | 预计工作量 | 说明 |
|--------|--------|-----------|------|
| **P1** | **错误回退** | 2 天 | DeepSeek API 失败时自动切换备用模型（如本地 ollama） |
| **P1** | **用户反馈** | 1 天 | 每条回复加 👍/👎 按钮，存入 ChromaDB 供后续分析 |
| **P1** | **监控日志** | 2 天 | 每次 LLM 调用记录：时间、prompt 前 200 字、response 前 200 字、耗时、token 数、费用估算 |
| **P1** | **缓存层** | 1-2 天 | 对 NL2SQL 等确定性高的请求做语义缓存（相同意图命中缓存） |

### 11.3 🟢 P2 — 锦上添花（有时间再做）

| 优先级 | 改进项 | 预计工作量 |
|--------|--------|-----------|
| **P2** | LLM 参数 UI | 1 天 |
| **P2** | 成本/用量面板 | 2 天 |
| **P2** | Prompt 版本管理 | 2 天 |
| **P2** | 多模态支持（上传 CSV/SQL） | 3 天 |
| **P2** | 权限分级 | 2 天 |

---

### 11.4 重点开发建议

鉴于你是小组汇报项目，建议聚焦 **P0 的三项**：

1. **流式输出** — 汇报时逐 token 打印的效果非常加分，观众能直观看到 AI 在"思考"
2. **对话窗口管理** — 防止长对话时 token 超预算导致出错，是基础技术债
3. **多步工具调用** — 这是目前架构的最大限制。当前 LLM 只能"问一句话 → 调一个工具 → 结束"。改为"问一句话 → LLM 规划 → 调工具 → 结果反馈 → LLM 再决策"的模式，才能发挥 Agent 的真正价值

如果 P0 都做完还有时间，**监控日志（P1）** 最值得做——汇报时打开日志面板，展示每次 LLM 调用的耗时和费用，能直观体现系统的工作量。
