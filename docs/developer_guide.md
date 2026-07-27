# NeuroSystem 开发者指南

> 面向开发者的完整项目逻辑框架文档  
> 最后更新: 2026-07-20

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
12. [可精简/非重点内容清单](#12-可精简非重点内容清单)
13. [神经科学家需求与项目功能匹配](#13-神经科学家需求与项目功能匹配)

---

## 0. 行业术语表

> 本项目涉及的关键技术概念，按领域分组。带 ⭐ 的是最核心的概念。

### 0.1 LLM 与 AI 推理

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **LLM** ⭐ | Large Language Model，大语言模型。能理解和生成自然文本的深度学习模型 | [`src/llm/client.py`](../src/llm/client.py) — 封装 DeepSeek API 调用 |
| **DeepSeek** | 本项目使用的 LLM 服务商（deepseek-v4-flash 模型），提供 OpenAI 兼容 API | [`.env`](../.env) 中配置 `DEEPSEEK_API_KEY` |
| **System Prompt** ⭐ | 系统级提示词，在对话开始时发给 LLM，定义其角色和行为规则 | [`src/llm/prompts.py`](../src/llm/prompts.py) — SQL 生成提示词；各 Agent execute() 中的 system message |
| **Function Calling** ⭐ | LLM 的能力：根据用户输入，从预定义的工具列表中选择一个并提取参数。不是 LLM 直接调用函数，而是 LLM 返回"我想用哪个工具+参数"，由代码去执行 | [`src/tools/definitions.py`](../src/tools/definitions.py) — 6 个工具的 JSON Schema；[`coordinator.py`](../src/agents/coordinator.py) 中 `llm.detect_intent()` |
| **Token** | LLM 的计量单位。1 token ≈ 0.75 个中文词或 0.25 个英文词。每次调用按 token 数计费 | [`base_agent.py`](../src/agents/base_agent.py) 中 `_truncate_history()` 做 token 预算控制 |
| **Temperature** | LLM 生成参数，控制输出的随机性。0.0 = 完全确定，1.0 = 高随机 | NL2SQL 用 `temperature=0.0`（确定性）；其他用默认值 |
| **Streaming / SSE** ⭐ | Server-Sent Events，服务器逐 token 推送生成结果，用户看到"打字机效果" | [`src/llm/api.py`](../src/llm/api.py) 中 `/query/stream` 端点已实现，前端未启用 |
| **Intent Detection / 意图识别** | LLM 判断用户想做什么（查数据/做仿真/看3D/闲聊） | [`coordinator.py`](../src/agents/coordinator.py) 中 `llm.detect_intent(query, tools)` |

### 0.2 向量与检索

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **Embedding / 向量嵌入** ⭐ | 将文本（一句话、一段代码）转换为一串数字（向量），语义相近的文本向量距离也近 | [`retriever.py`](../src/retrieval/retriever.py) 中 `SentenceTransformer.encode(text)` |
| **sentence-transformers** ⭐ | 开源库，提供预训练的文本向量化模型 | [`retriever.py`](../src/retrieval/retriever.py) — 加载 `all-MiniLM-L6-v2` |
| **all-MiniLM-L6-v2** ⭐ | 轻量级向量模型（384 维），在语义搜索任务上效果优秀，适合本地部署 | `CodeRetriever._embedding_model_name` |
| **ChromaDB** ⭐ | 开源向量数据库，存储向量 + 原始文本，支持语义检索 | [`memory_store.py`](../src/retrieval/memory_store.py)、[`retriever.py`](../src/retrieval/retriever.py)、[`mysql_schema.py`](../src/retrieval/mysql_schema.py) 三处独立使用 |
| **RAG** ⭐ | Retrieval-Augmented Generation，检索增强生成。先检索相关文档，再把文档作为上下文送给 LLM 回答 | [`context_builder.py`](../src/retrieval/context_builder.py) — 三段检索（记忆+代码+Schema）→ LLM |
| **Semantic Search / 语义搜索** | 基于含义而非关键词的搜索。"苹果好吃"和"fruit is tasty"语义相近但关键词不同 | `retriever.query()` — 用向量距离而非 LIKE/全文索引 |
| **AST / 抽象语法树** | 将代码解析为树状结构，可按函数/类为单位分块 | [`code_indexer.py`](../src/analysis/code_indexer.py) 中用 `ast` 模块解析 Python 文件 |

### 0.3 Web 框架与网络

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **Streamlit** ⭐ | 纯 Python Web UI 框架。写 Python 脚本就能生成交互式界面，无需 HTML/CSS/JS | [`ui/app.py`](../ui/app.py) — 整个前端 |
| **FastAPI** ⭐ | Python 高性能 Web 框架，支持异步，自动生成 API 文档 | [`src/llm/api.py`](../src/llm/api.py) — 所有后端 HTTP 端点 |
| **Uvicorn** | Python ASGI 服务器，运行 FastAPI 应用 | [`main.py`](../main.py) 中 `uvicorn.run(app, ...)` |
| **REST API** | HTTP 接口设计风格，用 GET/POST/PUT/DELETE 对应查/增/改/删 | [`api.py`](../src/llm/api.py) 中 `/query`、`/health`、`/settings` 等端点 |
| **CORS** | 跨域资源共享，允许浏览器访问不同域名的 API | [`api.py`](../src/llm/api.py) 中 `CORSMiddleware(allow_origins=["*"])` |
| **pydantic** | Python 数据验证库，定义数据结构并自动校验类型 | [`src/schemas/models.py`](../src/schemas/models.py) — `QueryRequest`、`QueryResponse` |

### 0.4 神经科学相关

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **Connectomics / 连接组学** ⭐ | 研究大脑中所有神经元之间连接关系的学科 | 项目核心领域 |
| **FlyWire** ⭐ | 普林斯顿大学维护的果蝇全脑连接组在线平台，包含数千万条突触数据 | [`flywire_service.py`](../src/services/flywire_service.py) 通过 CAVEclient 接入 |
| **CAVEclient** ⭐ | FlyWire 官方 Python SDK，用于程序化查询连接组数据 | [`flywire_service.py`](../src/services/flywire_service.py) 中初始化 `CAVEclient("flywire_fafb_public")` |
| **Brian2** ⭐ | 计算神经科学领域的脉冲神经网络仿真框架 | [`code_generator.py`](../src/services/code_generator.py) 生成代码 → [`simulation_runner.py`](../src/services/simulation_runner.py) 子进程执行 |
| **SNN / 脉冲神经网络** | Spiking Neural Network，模拟生物神经元通过脉冲（spike）传递信息的计算模型 | Brian2 生成的仿真代码 |
| **LIF 模型** | Leaky Integrate-and-Fire，泄漏积分-发放模型，最简单的神经元模型 | Jinja2 模板中 `{% else %}` 分支 |
| **Izhikevich 模型** | 能模拟多种发放模式的神经元模型（常规、快速、簇状等） | Jinja2 模板中 `{% if model_type == 'izhikevich' %}` 分支 |
| **AdEx 模型** | Adaptive Exponential，自适应指数模型，能模拟更多生物特性 | Jinja2 模板中 `{% if model_type == 'adex' %}` 分支 |
| **Neuropil** | 果蝇大脑中的神经纤维网区域，突触发生的地方。如 AL（触角叶）、MB（蘑菇体）等 | MySQL 表 `neuropil` 字段，79 种可能值 |
| **Neurotransmitter / 递质** | 神经元间传递信号的化学物质（GABA、ACH、GLUT、多巴胺等） | `neurons.nt_type` 字段 |
| **Neuroglancer** | Google 开发的 3D 神经元形态在线查看器 | `flywire_service.get_neuroglancer_url()` |
| **fafbseg + Navis + Plotly** | 获取 FlyWire mesh/骨架/突触，做脑模板镜像，并生成静态 PNG 与交互式 3D HTML | [`visualization_3d.py`](../src/services/visualization_3d.py) |

### 0.5 架构与工程

| 术语 | 解释 | 在本项目中的位置 |
|------|------|----------------|
| **Agent** ⭐ | 一个独立的 AI 功能模块，接收任务→执行→返回结果 | [`src/agents/`](../src/agents/) 下 4 个 Agent |
| **Coordinator** ⭐ | 路由调度中心，判断用哪个 Agent 处理用户请求 | [`coordinator.py`](../src/agents/coordinator.py) |
| **Self-reflection / 自省循环** | Agent 执行完结果后自我检查质量，不满意则重试 | `coordinator._is_unsatisfactory()` + 重试循环 |
| **Singleton / 单例模式** | 全局只有一个实例，避免重复创建 | `get_llm_client()`、`get_sql_executor()`、`get_flywire_service()` |
| **Subprocess / 子进程** | 在独立进程中执行命令，避免阻塞主进程或产生线程冲突 | `simulation_runner.run()` — 用 `subprocess.run([python, file])` |
| **Thread Safety / 线程安全** | 多线程环境下数据不冲突 | [`sql_executor.py`](../src/services/sql_executor.py) — 每次查询新建连接，不用全局连接 |
| **Jinja2** | Python 模板引擎，用 `{{ variable }}` 和 `{% if %}` 渲染文本 | [`code_generator.py`](../src/services/code_generator.py) — `BRIAN2_TEMPLATE` 渲染仿真代码 |
| **pydantic-settings** | 从 `.env` 文件读取配置的 Python 库 | [`config.py`](../src/utils/config.py) — 所有配置项 |
| **pymysql** | Python MySQL 驱动 | [`sql_executor.py`](../src/services/sql_executor.py) — `pymysql.connect()` |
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

**实际代码**（[`neuroscience_agent.py`](../src/agents/neuroscience_agent.py)，用于生成 SQL）：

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

**实际代码**（[`chat_agent.py`](../src/agents/chat_agent.py)，用于 RAG 问答）：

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

**实际代码**（[`flywire_agent.py`](../src/agents/flywire_agent.py)，`_nl_wrap` 方法）：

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

### 1.4 当前的数据流向总图（直接路由 → 多步工具调用 二级路由）

```
用户说 "AL 脑区有多少突触？"
  │
  ├─> Coordinator process_query()
  │     │
  │     ├─ ① 加载对话记忆（MemoryStore.query）
  │     ├─ ② 注入数据源提示
  │     │
  │     ├─ ③ 直接路由（关键词匹配，0 次 LLM）
  │     │     ├─ sim_keywords → FlyWireAgent（仿真）
  │     │     ├─ viz_keywords → FlyWireAgent（可视化）
  │     │     ├─ sql_keywords(≥2) → NeuroscienceAgent（NL2SQL）
  │     │     ├─ cave_keywords → FlyWireAgent（CAVE）
  │     │     ├─ chat_keywords → ChatAgent（聊天）
  │     │     └─ 都不匹配 → 进入多步调用
  │     │
  │     └─ ④ 多步调用（仅直接路由失败时，最多 8 步）
  │           │
  │           ├── Step 1 ────────────────────────────
  │           │  └─> LLM 决策（模式 A：纯提示词）    ← 1 次 LLM
  │           │       └─> 选择了 cave_query 工具
  │           │
  │           ├── Step 2 ────────────────────────────
  │           │  ├─> 执行 FlyWireAgent（CAVE 查询）
  │           │  └─> LLM 自然语言包装（模式 C）      ← 1 次 LLM
  │           │       └─> "AL 脑区共有 13,413..."
  │           │
  │           └── Step 3 ────────────────────────────
  │              └─> LLM 直接总结回答                 ← 0 次 LLM
  │
  └─> 返回最终结果

直接路由：0 次 LLM（纯关键词匹配）
多步调用：2+ 次 LLM（工具选择 + Agent 内部包装 + 总结）
```

### 1.5 对比：ChatAgent 的数据流（直接路由命中时）

```
用户说 "你好，请介绍一下你自己"
  │
  ├─> Coordinator process_query()
  │     ├─ ① 加载对话记忆
  │     ├─ ② 注入数据源提示
  │     └─ ③ 直接路由：chat_keywords 匹配 "你好"
  │           └─> ChatAgent（跳过 LLM 意图识别）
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
| **多步工具调用改了什么？** | **Coordinator 改为循环：LLM 决策 → 执行 → 结果喂回 → LLM 再决策。最多 8 步，第4步起自动移除非 LLM 工具强制总结。** |
| **模式 C 还准确吗？** | **准确，但注意范围。** 模式 C 是 Agent **内部**的单步包装。多步循环是 Coordinator **外部**的多步编排——两者是嵌套关系。 |
| 缓存会过期吗？ | **当前不会。** 需要手动清除。正式使用时应加版本号或时间戳判断 |
| **路由是怎么决策的？** | **两级路由：① 直接路由（关键词匹配，0 次 LLM）→ ② 多步工具调用（LLM 决策）。大部分常见查询走直接路由，无需 LLM 判断意图。** |


## 2. 项目总览

```
NeuroSystem/
│
├── [main.py](../main.py)                          # 唯一入口：python main.py [api\|ui\|index]
├── [.env](../.env)                             # DeepSeek API Key + DB 密码
│
├── ui/                              # 前端层（Streamlit）
│   ├── [app.py](../ui/app.py)                       # Streamlit 主入口，路由到各组件
│   ├── [components.py](../ui/components.py)                # 所有 UI 组件（登录/聊天/侧边栏/设置/数据渲染）
│   ├── [state.py](../ui/state.py)                     # Session State 初始化与管理
│   ├── [config.py](../ui/config.py)                    # CSS 样式 + 常量（API_URL, EXAMPLES, 颜色变量）
│   ├── [api_utils.py](../ui/api_utils.py)                 # HTTP 请求封装（/query, /settings, /health）
│   └── [i18n.py](../ui/i18n.py)                      # 中英文翻译字典（50+ key）
│
├── src/
│   ├── llm/                         # LLM 推理层
│   │   ├── [api.py](../src/llm/api.py)                   # FastAPI 网关（端口 8000，18 个端点）
│   │   ├── [client.py](../src/llm/client.py)                # DeepSeek API 客户端（generate/chat/detect_intent）
│   │   └── [prompts.py](../src/llm/prompts.py)               # NL2SQL System Prompt
│   │
│   ├── agents/                      # Agent 层（路由 + 执行）
│   │   ├── [base_agent.py](../src/agents/base_agent.py)            # 抽象基类 + token 预算控制
│   │   ├── [coordinator.py](../src/agents/coordinator.py)           # ⭐ 路由调度中心（意图识别 → 自省循环）
│   │   ├── [neuroscience_agent.py](../src/agents/neuroscience_agent.py)    # NL2SQL Agent
│   │   ├── [flywire_agent.py](../src/agents/flywire_agent.py)         # FlyWire Agent（连接/仿真/3D/CAVE）
│   │   ├── [chat_agent.py](../src/agents/chat_agent.py)            # RAG 聊天 Agent
│   │
│   ├── services/                    # 服务层
│   │   ├── [sql_executor.py](../src/services/sql_executor.py)          # MySQL SELECT 执行器
│   │   ├── [flywire_service.py](../src/services/flywire_service.py)       # CAVEclient 封装（连接/通路/递质）
│   │   ├── [simulation_runner.py](../src/services/simulation_runner.py)     # Brian2 子进程执行
│   │   ├── [code_generator.py](../src/services/code_generator.py)        # Brian2 代码生成（Jinja2 模板）
│   │   ├── [parameter_mapping.py](../src/services/parameter_mapping.py)     # 突触数量→仿真权重映射
│   │   └── [visualization_3d.py](../src/services/visualization_3d.py)      # Plotly 3D 渲染（神经元形态/连接网络）
│   │
│   ├── tools/                       # Function Calling 工具定义
│   │   ├── [definitions.py](../src/tools/definitions.py)           # 6 个工具的 JSON Schema（Function Calling）
│   │   └── [db_schema.py](../src/tools/db_schema.py)             # MySQL 表结构获取
│   │
│   ├── retrieval/                   # RAG 检索层
│   │   ├── [context_builder.py](../src/retrieval/context_builder.py)       # 三源 RAG 编排（对话 + 代码 + Schema）
│   │   ├── [retriever.py](../src/retrieval/retriever.py)             # 代码块语义检索（ChromaDB）
│   │   ├── [memory_store.py](../src/retrieval/memory_store.py)          # 对话记忆存储（ChromaDB）
│   │   ├── [rule_store.py](../src/retrieval/rule_store.py)            # 业务规则库
│   │   └── [mysql_schema.py](../src/retrieval/mysql_schema.py)          # MySQL Schema 向量索引
│   │
│   ├── analysis/                    # AST 代码分块引擎（供 RAG CodeRetriever 使用）
│   ├── [schemas/models.py](../src/schemas/models.py)            # Pydantic 数据模型
│   └── utils/                       # 工具
│       ├── [config.py](../src/utils/config.py)                # 全局配置（pydantic-settings → .env）
│       ├── [logger.py](../src/utils/logger.py)                # 统一日志（GBK 兼容）
│       ├── [auth.py](../src/utils/auth.py)                  # 登录/注册/Token
│       ├── [persistence.py](../src/utils/persistence.py)           # 会话持久化 JSON
│       └── [retry.py](../src/utils/retry.py)                 # 指数退避重试装饰器
│
├── data/                            # 运行时数据
│   ├── chroma/                      # ChromaDB 持久化
│   └── output/                      # 仿真代码 + 3D HTML 输出
│
├── [tests/](../tests/)                           # 测试
│   ├── [smoke/](../tests/smoke/)
│   ├── [integration/](../tests/integration/)
│   ├── [evaluation/](../tests/evaluation/)
│   └── [unit/](../tests/unit/)
│
└── docs/                            # 文档
    ├── architecture.md
    ├── task_rules.md
    └── developer_guide.md           # ← 你在这里
```

### 🔗 链路分组

以下是各个核心链路涉及的文件，按数据流方向排列：

| 链路 | 数据流路径 | 涉及的文件 |
|------|-----------|-----------|
| **🧬 CAVE 链路** | 用户 → Coordinator → FlyWireAgent → flywire_service (CAVEclient) → FlyWire API | [`coordinator.py`](../src/agents/coordinator.py) → [`flywire_agent.py`](../src/agents/flywire_agent.py) → [`flywire_service.py`](../src/services/flywire_service.py) + [`visualization_3d.py`](../src/services/visualization_3d.py) |
| **🗄️ NL2SQL 链路** | 用户 → Coordinator → NeuroscienceAgent → sql_executor → MySQL | [`coordinator.py`](../src/agents/coordinator.py) → [`neuroscience_agent.py`](../src/agents/neuroscience_agent.py) → [`sql_executor.py`](../src/services/sql_executor.py) + [`tools/db_schema.py`](../src/tools/db_schema.py) + [`llm/prompts.py`](../src/llm/prompts.py) |
| **🧠 仿真链路** | 用户 → Coordinator → FlyWireAgent → code_generator → simulation_runner → Brian2 | [`coordinator.py`](../src/agents/coordinator.py) → [`flywire_agent.py`](../src/agents/flywire_agent.py) → [`code_generator.py`](../src/services/code_generator.py) + [`simulation_runner.py`](../src/services/simulation_runner.py) + [`parameter_mapping.py`](../src/services/parameter_mapping.py) |
| **💬 聊天链路** | 用户 → Coordinator → ChatAgent → ContextBuilder (RAG) → LLM | [`coordinator.py`](../src/agents/coordinator.py) → [`chat_agent.py`](../src/agents/chat_agent.py) → [`retrieval/`](../src/retrieval/) (retriever + memory_store + context_builder) |
| **📊 FlyWire 可视化** | 用户 → Coordinator → FlyWireAgent → fafbseg/Navis → PNG + Plotly HTML | [`coordinator.py`](../src/agents/coordinator.py) → [`flywire_agent.py`](../src/agents/flywire_agent.py) → [`visualization_3d.py`](../src/services/visualization_3d.py) |

### [`main.py`](../main.py)

| 命令 | 效果 | 端口 |
|------|------|------|
| `python main.py` | 同时启动 API 后端 + Streamlit 前端 | 8000 + 8501 |
| `python main.py api` | 仅启动 FastAPI 后端 | 8000 |
| `python main.py ui` | 仅启动 Streamlit 前端 | 8501 |
| `python main.py index` | 重建 ChromaDB 代码索引 | - |

启动时序：
1. `run_api_server()` → uvicorn 启动 FastAPI（[`src/llm/api.py`](../src/llm/api.py) 中的 `app` 对象）
2. `run_streamlit_ui()` → 使用项目 `.venv` 执行 `python -m streamlit run` 启动 [ui/app.py](../ui/app.py)，避免命中 PATH 中的旧版 Streamlit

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
  │    ├─ ③ 直接路由（关键词匹配，无 LLM）
  │    │     ├─ 匹配成功 → 直接分派 Agent，跳过多步
  │    │     └─ 匹配失败 → 进入多步工具调用
  │    ├─ ④ 多步工具调用（最多 8 步，仅直接路由失败时）
  │    │     ├─ Step 1: LLM 选择工具               ← 1次LLM
  │    │     ├─ Step 2: Agent 执行 + NL 包装       ← +1次LLM
  │    │     └─ Step 3+: LLM 总结或继续调工具      ← 0~N次LLM
  │    ├─ ⑤ Agent 内部 LLM 调用                    ← +1次LLM
  │    │     └─ ChatAgent: RAG 回答
  │    │     └─ FlyWireAgent: _nl_wrap() 自然语言包装
  │    │     └─ NeuroscienceAgent: SQL 生成 + NL 包装（2~4次）
  │    └─ ⑥ 保存对话记忆（MemoryStore.save）
  │
  └─ 响应层层返回
       api.py → api_utils.py → components.py → 用户看到回答
  │
  └─ 响应层层返回
       api.py → api_utils.py → components.py → 用户看到回答
```

---

## 5. 各链路详细通路

### 5.1 NL2SQL 链路

**路由判断**：直接路由（关键词匹配 `sql_keywords` ≥2个）或 LLM 多步选择 `nl2sql` 工具

**LLM 调用次数**：2~4 次（SQL 生成 1 次 + NL 包装 1 次；空结果时 +2 次反思诊断）

```
用户: "AL 脑区有多少突触？"
  │
  ├─ coordinator: 直接路由（关键词匹配 "脑区"+"多少"=2个）→ nl2sql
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

**使用的提示词**（[`src/llm/prompts.py`](../src/llm/prompts.py) 中的 `get_sql_system_prompt`）：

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

**路由判断**：直接路由（关键词匹配 `cave_keywords`）或 LLM 多步选择 `cave_query` 工具

**LLM 调用次数**：1 次（直接路由时仅 `_nl_wrap` 包装；多步时 +1 次工具选择）

```
用户: "找出发射 GABA 的神经元"
  │
  ├─ coordinator: 直接路由（关键词 "GABA" 匹配 CAVE/Multi-step）→ cave_query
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

**路由判断**：直接路由（关键词匹配 `sim_keywords`）

**LLM 调用次数**：1 次（直接路由 → FlyWireAgent → `_nl_wrap` 包装结果）

```
用户: "仿真 720575940613865000"
  │
  ├─ coordinator: 直接路由（关键词 "仿真" 匹配 sim_keywords）→ FlyWireAgent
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

**路由判断**：直接路由（关键词匹配 `viz_keywords`）

**LLM 调用次数**：1 次（直接路由 → FlyWireAgent → `_nl_wrap` 包装结果）

```
用户: "可视化 720575940613865000"
  │
  ├─ coordinator: 直接路由（关键词 "可视化" 匹配 viz_keywords）→ FlyWireAgent
  │
  ├─ flywire_agent.execute()
  │    │
  │    ├─ Visualization3DService.visualize(root_ids, mode=...)
  │    │     ├─ fafbseg 获取真实 mesh / skeleton / synapses
  │    │     ├─ navis.mirror_brain(template="FLYWIRE") 做镜像
  │    │     └─ navis.plot2d + navis.plot3d 输出 PNG / HTML（失败明确报错）
  │    │
  │    ├─ 返回 {status, html_path, neuron_count, connection_count}
  │    │
  │    └─ _nl_wrap(task, "已生成 3D 可视化...")      ← +1次LLM
```

### 5.5 RAG 通用问答链路

**路由判断**：直接路由（关键词匹配 `chat_keywords`）或多步调用 LLM 选取 `chat` 工具

**LLM 调用次数**：1 次（直接路由时仅 ChatAgent 的 RAG 回答；多步时 +1 次工具选择）

```
用户: "项目的技术栈有哪些？"
  │
  ├─ coordinator: 直接路由（关键词 "技术栈" 未匹配任何关键词，走多步）
  │    └─ 或直接路由（"什么是"匹配 chat_keywords）→ ChatAgent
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
| 文件 | [`src/agents/coordinator.py`](../src/agents/coordinator.py) |
| 调用方 | [`src/llm/api.py`](../src/llm/api.py)（FastAPI 端点 `/query`） |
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
  ├── ③ 直接路由（关键词匹配，无 LLM）← 2026-07-18 新增
  │     ├── _try_direct_route(query)               ← 纯关键词判断（无 LLM 调用）
  │     ├── 仿真关键词(n个) → FlyWireAgent          ← 0 次 LLM
  │     ├── 可视化关键词(n个) → FlyWireAgent         ← 0 次 LLM
  │     ├── SQL关键词(≥2个) → NeuroscienceAgent     ← 0 次 LLM
  │     ├── CAVE关键词(n个) → FlyWireAgent          ← 0 次 LLM
  │     ├── 聊天关键词(n个) → ChatAgent              ← 0 次 LLM
  │     ├── 匹配成功 → 直接返回，跳过多步循环
  │     └── 匹配失败 → 进入步骤 ④ 多步调用
  │
  ├── ④ 多步工具调用（最多 8 步，仅直接路由失败时）
  │     ├── Step 1: LLM 从工具列表中选择           ← 1 次 LLM（意图识别）
  │     ├── Step 2: 执行工具对应 Agent              ← 工具执行
  │     ├── Step 3: Agent 内部 LLM 包装结果         ← +1 次 LLM
  │     ├── Step 4+: LLM 判断是否继续调工具         ← 0~N 次 LLM
  │     ├── 重复工具检测: 同一工具调用 2 次则强制总结
  │     └── 步骤 ≥4 时自动移除工具，强制 LLM 总结
  │
  ├── ⑤ 自省循环（多步调用内部）
  │     ├── _is_unsatisfactory(result)             ← 规则判断（无 LLM）
  │     └── 不满意 → context["_retry_feedback"] → 重试
  │
  └── ⑥ 保存对话记忆
        └── MemoryStore.save(query, response)      ← 存入 ChromaDB
```

### 6.3 关键函数详解

| 函数 | 参数 | 返回值 | 逻辑 |
|------|------|--------|------|
| `process_query()` | query, session_id, context, source, mysql_table, mode | `{status, response, ...}` | 见上方流程图 |
| `_try_direct_route()` | query, context, session_id, source | dict（成功）或 None（失败） | 关键词匹配，0 次 LLM。匹配成功直接返回，失败返回 None 触发多步 |
| `_process_with_multi_step()` | query, context, session_id | `{status, response, ...}` | LLM 多步循环（最多 8 步），LLM 选工具 → 执行 → 结果喂回 LLM |
| `_is_unsatisfactory()` | result, query | None（满意）或 str（不满原因） | 纯规则判断：空回复、含错误、0 条记录 |
| `_get_agent()` | name（nl2sql/flywire/chat/analysis） | Agent 实例 | 延迟初始化 |

### 6.4 路由映射表

#### 直接路由（关键词匹配，无 LLM）

| 关键词列表 | 匹配条件 | 路由到 |
|-----------|---------|-------|
| `sim_keywords`（仿真/模拟/lif/izhikevich/...） | 任意 1 个 | `FlyWireAgent`（仿真） |
| `viz_keywords`（3d/可视化/neuroglancer/...） | 任意 1 个 | `FlyWireAgent`（可视化） |
| `sql_keywords`（表/记录/统计/gaba/神经元/...） | ≥2 个 或 source=mysql | `NeuroscienceAgent`（NL2SQL） |
| `cave_keywords`（cave/flywire/上游/下游/...） | 任意 1 个 | `FlyWireAgent`（CAVE） |
| `chat_keywords`（什么是/你好/帮助/能力/...） | 任意 1 个 | `ChatAgent`（RAG 问答） |
| **以上都不匹配** | — | 回退到多步工具调用 |

#### 多步工具调用（LLM 决策）

```
LLM 选择的工具名              →  映射到的 Agent
nl2sql                       →  NeuroscienceAgent
flywire_query / run_simulation →  FlyWireAgent
cave_query / visualize_neuron  →  FlyWireAgent
chat                         →  ChatAgent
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

#### [`ui/app.py`](../ui/app.py)
| 函数 | 职责 | 关键逻辑 |
|------|------|---------|
| `main()` | Streamlit 主循环 | 渲染登录 → 侧边栏 → 聊天输入 → 3 个 Tab → 持久化保存 |

#### [`ui/components.py`](../ui/components.py)
| 函数 | 职责 | 关键逻辑 |
|------|------|---------|
| `render_login_page()` | 登录/注册界面 | 调用 `auth.login()` / `auth.register()` |
| `render_sidebar()` | 侧边栏 | 语言切换、新建对话、历史列表、数据源选择、后端状态 |
| `render_chat_tab()` | 聊天主界面 | 消息气泡渲染、_awaiting_response 处理、示例问题 |
| `process_query()` | 发送查询 | 组装参数 → `api_post_query()` → 追加 assistant 消息 |
| `render_data()` | 数据渲染 | 表格/JSON/代码/3D HTML 按类型渲染 |

#### [`ui/state.py`](../ui/state.py)
| 函数 | 职责 | 关键逻辑 |
|------|------|---------|
| `init_state()` | 初始化所有 session_state | data_source, pending_query, _ui_lang, conversations, user 等 |
| `make_conversation()` | 创建新对话 | id=uuid, messages=[], title="新对话", created_at |
| `get_current_conversation()` | 获取当前对话 | 按 current_conversation_id 查找 |

#### [`ui/api_utils.py`](../ui/api_utils.py)
| 函数 | 职责 |
|------|------|
| `api_get_health()` | GET /health |
| `api_get_settings()` | GET /settings |
| `api_update_settings(data)` | POST /settings |
| `api_post_query(query, session_id, source, mysql_table)` | POST /query（核心） |
| `api_post_query_stream(query, session_id, callback)` | POST /query/stream（SSE，当前未使用） |

#### [`ui/config.py`](../ui/config.py)
| 常量 | 值 |
|------|-----|
| `API_URL` | `http://127.0.0.1:8000` |
| `EXAMPLES` | 5 条示例问题 |
| `CSS` | 完整的 Streamlit 样式覆盖（深色侧边栏、聊天气泡、按钮等） |

#### [`ui/i18n.py`](../ui/i18n.py)
| 结构 | 说明 |
|------|------|
| `_t = {"zh": {...}, "en": {...}}` | 50+ 条翻译键值对 |
| `_(key)` | 根据 `st.session_state._ui_lang` 获取翻译 |

### 7.2 后端层 (`src/`)

#### [`src/llm/api.py`](../src/llm/api.py)
| 端点 | 方法 | 职责 |
|------|------|------|
| `/` | GET | 返回 {name, version, status} |
| `/health` | GET | 健康检查 + Agent 状态 |
| `/query` | POST | **核心**：接收用户查询，转 Coordinator 处理 |
| `/query/stream` | POST | SSE 流式（已实现但前端未启用） |
| `/chat` | POST | 多轮聊天端点（带历史上下文） |
| `/settings` | GET/POST | 读取/更新 UI 可配置项 |
| `/reindex` | POST | 重建 ChromaDB 代码索引 |
| `/session/{session_id}` | GET | 获取指定会话详情 |
| `/sessions` | GET | 获取所有会话列表 |
| `/session/{session_id}` | DELETE | 删除指定会话 |
| `/clear` | GET | 清除所有会话 |
| `/simulation/image/{filename}` | GET | 提供仿真结果 PNG 图片 |
| `/visualize/neuron/{neuron_id}` | GET | 3D 神经元网格可视化 |
| `/visualize/neuron/{neuron_id}/synapses` | GET | 3D 突触可视化 |
| `/visualize/circuit` | POST | 3D 电路可视化 |
| `/visualize/skeleton/{neuron_id}` | GET | 骨架 3D 可视化 |
| `/visualize/connectivity/{neuron_id}` | GET | 兼容旧版的 3D 连接可视化 |
| `/visualize/flywire` | POST | 统一真实数据接口：mesh/skeleton/synapses/mirror/circuit |
| `/visualize/artifact/{filename}` | GET | 下载或展示生成的 HTML/PNG |

| 关键函数 | 职责 |
|---------|------|
| `_get_coordinator()` | 延迟初始化 Coordinator |
| `_get_viz_service()` | 延迟初始化 Visualization3DService |
| `process_query()` | 异步包装 Coordinator.process_query()，支持超时 |

#### [`src/llm/client.py`](../src/llm/client.py)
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

#### [`src/agents/coordinator.py`](../src/agents/coordinator.py)
| 方法 | 职责 | 关键逻辑 |
|------|------|---------|
| `process_query(query, session_id, context, source, mysql_table, mode)` | **核心入口** | 见第 3 节生命周期 |
| `_try_direct_route(query, context, session_id, source)` | 直接路由（关键词匹配） | 5 组关键词匹配，0 次 LLM；成功直接返回，失败返回 None |
| `_process_with_multi_step(query, context, session_id)` | 多步工具调用 | LLM 循环（最多 8 步），重复工具检测 + 步骤≥4 强制总结 |
| `_run_agent_once(agent, tool_name, query, context, args)` | 单次 Agent 执行 | 根据 tool_name 增强参数 |
| `_is_unsatisfactory(result, query)` | 自省检查 | 规则判断（无 LLM） |
| `_get_agent(name)` | 延迟初始化 Agent | nl2sql→NeuroscienceAgent, flywire→FlyWireAgent, chat→ChatAgent |
| `_seed_rules()` | 启动时导入规则 | 解析 docs/task_rules.md → ChromaDB |

**自省检查规则**：
1. `result.success == False` → 不满意
2. response 长度 < 5 → 不满意
3. 包含 NL2SQL fallback 关键词 → 不满意
4. 包含 报错/失败/exception → 不满意
5. "共 0 条记录" → 不满意（尝试修正）
6. 以上都不满足 → 满意

#### [`src/agents/neuroscience_agent.py`](../src/agents/neuroscience_agent.py)
| 方法 | 职责 | 调用链 |
|------|------|--------|
| `execute(task, context)` | 主入口 | `_process_nl_to_sql()` → 执行 → `_reflect_and_retry()` → NL wrap |
| `_process_nl_to_sql(user_input, context)` | 自然语言→SQL | get_db_schema → get_sql_system_prompt → LLM.chat → _extract_sql |
| `_reflect_and_retry(user_input, original_sql, executor)` | 空结果反思 | 3 步：诊断 SQL → 执行 → 修正 SQL |
| `_extract_sql(text)` | 从 LLM 回复提取 SQL | 正则匹配 ```sql...``` 或纯 SQL 语句 |

#### [`src/agents/flywire_agent.py`](../src/agents/flywire_agent.py)
| 方法 | 职责 | 调用链 |
|------|------|--------|
| `execute(task, context)` | 主入口 | 关键字匹配 → 各分支 → `_nl_wrap()` |
| `_handle_cave_query(task)` | CAVE 通用查询 | 通路/递质/分类/脑区分布 |
| `_nl_wrap(task, raw_data, system_hint)` | LLM 自然语言包装 | LLM.chat(system + user prompt) |
| `_extract_id(text)` | 提取神经元 ID | 正则 `\d{15,}` |

**响应分支**（优先级从高到低）：
1. CAVE 关键词匹配 → `_handle_cave_query`
2. 3D/可视化 → `Visualization3DService.visualize`（fafbseg/Navis）
3. neuroglancer → `get_neuroglancer_url`
4. 下游 → `get_downstream_partners`
5. 上游 → `get_upstream_partners`
6. 仿真 → `code_generator` + `simulation_runner`
7. fallback → `get_neuron_info`

#### [`src/agents/chat_agent.py`](../src/agents/chat_agent.py)
| 方法 | 职责 | 调用链 |
|------|------|--------|
| `execute(task, context)` | 主入口 | ContextBuilder.build → LLM.chat |

#### [`src/services/sql_executor.py`](../src/services/sql_executor.py)
| 方法 | 职责 | 关键设计 |
|------|------|---------|
| `execute(sql, max_rows)` | 执行 SELECT | 每次新建 pymysql.connect()（线程安全） |
| `format_as_text(result)` | 结果格式化 | 转为可读文本 |

#### [`src/services/code_generator.py`](../src/services/code_generator.py)
| 方法 | 职责 |
|------|------|
| `generate_code(config, model_type, ...)` | 渲染 Jinja2 模板 |
| `generate_from_circuit_data(circuit_data, ...)` | 从环路数据生成 |
| `save_code(code, filepath)` | 保存到文件 |

---

## 8. 完整提示词清单 — 深入讲解

> 本章列出项目中**所有发送给 DeepSeek LLM 的提示词**，共 **35+ 个**来源，分布在 8 个文件中。
> 每个提示词都标注了：**文件路径:行号**、**完整文本**、**触发时机**、**作用详解**、**错误后果**。

---

### 8.1 核心身份提示词 `settings.SYSTEM_PROMPT` / `SYSTEM_PROMPT_BASE`

| 项目 | 内容 |
|------|------|
| **位置** | `src/utils/config.py:87`（`settings.SYSTEM_PROMPT`）与 `src/llm/prompts.py:10`（常量，二者内容相同） |
| **完整文本** | `"你是一位果蝇神经科学 AI 专家，精通连接组学（connectomics）、计算神经科学和 FlyWire 数据平台。请根据提供的上下文准确回答用户问题。"` |
| **触发时机** | 每次 ChatAgent.execute() 启动时，作为 system message 的第一条发给 LLM |

**🔍 作用详解：**
这是整个系统中**最基础的身份提示词**。它完成三件事：
1. **定义领域身份** — 告诉 LLM 它是"果蝇神经科学 AI 专家"，限制回答范围到神经科学，防止 LLM 随意发散到其他领域。
2. **声明专业范围** — 列举三个核心能力：连接组学（连接图谱分析）、计算神经科学（建模仿真）、FlyWire 平台（数据查询）。这相当于给 LLM 画了一个"能力圈"。
3. **规定输出方式** — "根据提供的上下文准确回答"要求 LLM 不要自由发挥，必须基于后续添加的 RAG 上下文信息。

**❌ 如果缺失/错误：**
- LLM 会退化为通用聊天机器人，回答可能偏离神经科学领域
- 可能编造不存在的功能或数据（幻觉）
- 没有领域约束时可能回答无关问题

---

### 8.2 NL2SQL 提示词体系（9 个提示词）

> 这是整个项目中最复杂的提示词体系，负责将用户自然语言 → 安全的 MySQL SELECT 语句。分 4 层：表结构描述 + SQL 生成 + 表名强制 + 反馈重试。

#### 8.2.1 `SQL_SCHEMA_DESCRIPTION` — 数据库 Schema 描述

| 项目 | 内容 |
|------|------|
| **位置** | [`src/llm/prompts.py:14-91`](../src/llm/prompts.py)，模块级常量 |
| **完整文本** | 约 2500 字的四表结构描述（connections_no_threshold/connection、names、neurons、classification），包含字段说明、JOIN 关系、6 条核心 SQL 规则、输出格式约束 |
| **触发时机** | 每次 `get_sql_system_prompt()` 被调用时，格式化为完整 prompt 的一部分 |

**🔍 作用详解：**
这是 NL2SQL 的**知识库**。它包含四个方面：
1. **表结构知识** — 4 张表的每个字段的含义、类型、用途。LLM 没有这个信息就无法知道数据库里有什么可用。
2. **关联关系** — 表之间的 JOIN 键（如 `connections_no_threshold.pre_root_id → names.root_id`），让 LLM 能生成正确的多表 JOIN 语句。
3. **核心 SQL 规则** — 6 条硬性规则，如"脑区匹配必须用 LIKE 前缀"、"递质查询必须用 neurons.nt_type"、"禁止用 classification.nerve 查询脑区"。这些规则来自实际经验——LLM 天然倾向于用 `=` 精确匹配，但 neuropil 值实际上是 `'AL_L'`、`'AL_R'` 这种带后缀的值，必须用 `LIKE 'AL%'` 才能匹配全。
4. **输出格式约束** — 要求 LLM 只输出纯 SQL，不要任何解释。如果 LLM 在 SQL 前后加了注释或解释，`_extract_sql()` 函数就无法提取出纯 SQL。

**❌ 如果缺失/错误：** LLM 会生成大量错误的 SQL（用错表名、用错 JOIN 键、用 `=` 匹配脑区导致 0 结果、使用了 `DESCRIBE` 等非 SELECT 语句导致执行器拒绝执行）。

---

#### 8.2.2 `get_sql_system_prompt()` — SQL 生成主提示词

| 项目 | 内容 |
|------|------|
| **位置** | [`src/llm/prompts.py:95-113`](../src/llm/prompts.py)，函数 |
| **完整文本** | `"你是一个 SQL 专家，需要根据以下数据库结构将用户问题转换为一条 SELECT 语句。"` + `SQL_SCHEMA_DESCRIPTION`（格式化后填入实际表名）+ `"用户问题：{user_input}"` |
| **触发时机** | `NeuroscienceAgent._process_nl_to_sql()` 每次调用时，构建完整的 SQL 生成 messages |

**🔍 作用详解：**
这是 NL2SQL 的**主入口提示词**。它有一个关键机制：根据用户选择的表（new/old）动态切换表名描述。如果用户选了"新表(2200万)"，prompt 中使用 `connections_no_threshold`；如果选了"旧表(105万)"，使用 `connection`。这个选择直接影响后续 SQL 生成的表名和 JOIN 策略。

---

#### 8.2.3 强制表名指令

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/neuroscience_agent.py:232-238`](../src/agents/neuroscience_agent.py)，`_process_nl_to_sql()` 方法内 |
| **完整文本** | `"\n\n【🚨 强制表名指令 - 必须遵守】\n当前数据库中连接表的名称为 **\`{correct}\`**。\n表 \`{wrong}\` **不存在于当前数据库中**，使用它会返回空结果。\n你**只能**使用 \`{correct}\` 表。任何对 \`{wrong}\` 的引用都是错误的。"` |
| **触发时机** | 每次 SQL 生成前，附加到 system prompt 末尾 |

**🔍 作用详解：**
这是一个**防御性提示词**，解决 LLM 最常见的错误——用错表名。DeepSeek 的训练数据中包含大量 MySQL 示例，LLM 天然倾向于使用常见的表名如 `connection`、`synapses`、`neurons`。即使主 prompt 中已经指定了正确的表名，LLM 仍然有概率在生成的 SQL 中使用错误的表名。这个指令用"🚨 强制"和"必须遵守"等强烈措辞，加上"不存在于当前数据库中"的后果说明，最大限度减少 LLM 犯此错误的概率。

---

#### 8.2.4 `_reflect_and_retry()` 诊断提示词

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/neuroscience_agent.py:172-185`](../src/agents/neuroscience_agent.py)，`_reflect_and_retry()` Step 1 |
| **完整文本** | 系统 prompt：`"你是一个 SQL 诊断专家。只输出纯 SQL，不要解释。"`；用户 prompt：`"你是一个 SQL 诊断专家。以下查询返回了 0 条结果：```sql\n{original_sql}\n```\n\n数据库结构：{schema}\n\n可能的原因：\n1. 列名写错了\n2. 表名写错了\n3. WHERE 条件的值格式不对（如该用 LIKE 却用了 =）\n4. 使用了错误的运算符\n5. 数据真的不存在\n\n请生成一条**诊断 SQL** 来验证你的假设，例如检查某个列实际有哪些值：\n输出纯 SELECT 语句，以分号结尾，不要任何解释。"` |
| **触发时机** | SQL 执行返回 0 条结果时触发，进入反思循环 |

**🔍 作用详解：**
这是 NL2SQL 链路的**自我修正机制**。当第一次 SQL 查询返回 0 条记录时，不是直接告诉用户"没有数据"，而是让 LLM 自己诊断问题。它给 LLM 列出了 5 种可能的原因，引导 LLM 生成一条"诊断 SQL"（如 `SELECT DISTINCT group FROM names LIMIT 20`）来探查数据分布，而不是盲目猜测。

---

#### 8.2.5 `_reflect_and_retry()` 修正提示词

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/neuroscience_agent.py:199-207`](../src/agents/neuroscience_agent.py)，`_reflect_and_retry()` Step 3 |
| **完整文本** | 系统 prompt：`"你是一个 SQL 专家。根据诊断结果修正 SQL 语句。"`；用户 prompt：`"用户原始问题：{user_input}\n\n原 SQL 返回了 0 条结果：```sql\n{original_sql}\n```\n\n你执行了诊断查询并发现：```\n{diag_text}\n```\n\n数据库结构：{schema}\n\n请根据诊断结果，生成一条修正后的 SELECT 语句，以分号结尾。"` |
| **触发时机** | 诊断 SQL 执行完毕后，让 LLM 基于诊断发现修正原始 SQL |

**🔍 作用详解：**
这是反思循环的**最终修复步骤**。LLM 先执行诊断 SQL（上一步），看到了实际的数据库内容（如某个字段有哪些实际值），然后基于这些实际数据修正原始 SQL。这个"观察→修正"的循环是 NL2SQL 准确性的关键保障。

---

#### 8.2.6 重试反馈引导

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/neuroscience_agent.py:265-280`](../src/agents/neuroscience_agent.py)，`_process_nl_to_sql()` 方法内 |
| **完整文本** | `"【上次尝试的反馈】{feedback}\n\n请分析失败原因，重新生成 SQL。注意：\n- 如果 SQL 返回 0 条记录，请尝试不同的查询策略\n  - 先用 SELECT DISTINCT \`group\` FROM names WHERE ... 看实际有哪些值\n  - 或放宽条件（如不用 AND 用 OR，或去掉一个条件）\n  - 或改用 LEFT JOIN / UNION\n- 如果用户想查表结构，请使用 SELECT ... FROM INFORMATION_SCHEMA.COLUMNS\n- 确保输出是纯 SELECT 语句，以分号结尾\n- 不要输出 -- NO_SQL 除非用户问题与数据库完全无关"` |
| **触发时机** | 当 Coordinator 的自省循环提供了 `_retry_feedback`（不满意原因）时注入 |

**🔍 作用详解：**
这是 Coordinator 自省循环和 NL2SQL 之间的**接口提示词**。当 Coordinator 的 `_is_unsatisfactory()` 判断 SQL 结果不满意（如返回 0 条、响应过短等）时，会把不满意原因传给 NeuroscienceAgent。这个 prompt 把这些反馈注入到 SQL 生成流程中，让 LLM 在重试时知道上一次为什么失败。

---

#### 8.2.7 注入业务规则

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/neuroscience_agent.py:240-250`](../src/agents/neuroscience_agent.py)，`_process_nl_to_sql()` 方法内 |
| **完整文本** | `"\n\n【任务规则】\n" + rules_text`（rules_text 从 ChromaDB RuleStore 动态检索，内容来自 `docs/task_rules.md`） |
| **触发时机** | 每次 SQL 生成时，如果 RuleStore 中有与 SQL 相关的规则 |

**🔍 作用详解：**
这是从文档驱动的**动态规则注入**。项目中的 [`docs/task_rules.md`](../docs/task_rules.md) 文件维护了业务规则，启动时被自动解析并存入 ChromaDB RuleStore。这些规则在 SQL 生成时被检索出来，作为额外约束注入 prompt。这样业务规则可以写在文档里，不用改代码。

---

#### 8.2.8 NL 包装提示词（NeuroscienceAgent）

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/neuroscience_agent.py:113-123`](../src/agents/neuroscience_agent.py)，`execute()` 方法末尾 |
| **完整文本** | 系统：`"你是一位果蝇神经科学 AI 助手，用自然语言回答用户问题。"`；用户：`"用户问题：{task}\n\n系统从 MySQL 果蝇连接组数据库查询到以下结果：\n{formatted}\n\n请用自然语言回答用户，解释数据含义（如涉及数字可给出解读），语气专业、简洁。不要提及 SQL 或数据库细节。"` |
| **触发时机** | 每次 SQL 成功执行后，将原始数据表格包装为自然语言 |

**🔍 作用详解：**
这是"模式 C"（LLM 包装）在 NL2SQL 链路中的具体实现。SQL 执行器返回的是原始表格数据（行列结构），不能直接展示给用户。这个 prompt 让 LLM 把表格数据转化为自然语言段落。特别注意最后一句"不要提及 SQL 或数据库细节"——这是**隐藏 SQL 痕迹**的关键指令，确保用户看到的是纯自然语言回答，看不到 SQL 语句。

---

### 8.3 路由与调度提示词体系（5 个提示词）

> 这是 Coordinator 用来控制查询路由和多步决策的提示词体系。

#### 8.3.1 `detect_intent()` — 意图识别/Function Calling 路由提示词

| 项目 | 内容 |
|------|------|
| **位置** | [`src/llm/client.py:196`](../src/llm/client.py)，`detect_intent()` 方法 |
| **完整文本** | 系统 prompt：`"你是一个路由助手。根据用户的问题，选择最合适的工具并返回。只返回工具调用，不要额外解释。"`（注意这个 prompt 很短，真正的工具定义在 [`definitions.py`](../src/tools/definitions.py) 中作为 functions 参数传入） |
| **触发时机** | 当 Coordinator 走多步调用路径时，第一步由 LLM 选择工具 |

**🔍 作用详解：**
这是**多步工具调用的入口路由提示词**。它告诉 LLM 它充当的是"路由助手"角色，任务是根据用户问题从预定义的工具列表中选择最合适的工具。关键约束是"只返回工具调用，不要额外解释"——因为 LLM 的响应会被解析为工具调用 JSON，任何多余文本都会导致解析失败。实际的路由逻辑不在 prompt 文本中，而在 OpenAI Function Calling 的 `tools` 参数中（即 [`definitions.py`](../src/tools/definitions.py) 的 6 个工具定义）。

---

#### 8.3.2 `_multi_step_system_prompt()` — 多步工具调用系统提示

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/coordinator.py:168`](../src/agents/coordinator.py)，静态方法 |
| **完整文本** | `"你是一位果蝇神经科学 AI 助手。你可以分步使用工具来回答用户的问题。\n\n关键规则：\n1. 尽可能用最少的步骤完成任务（通常 1-3 步即可）\n2. 每一步可以调用 1 个或多个工具来并行执行\n3. 一旦收集到足够的信息，立即给出最终回答——不要再调用额外工具\n4. 工具返回的结果已经包含了你需要的所有数据，直接使用它们来回答\n5. 不要在同一个工具上反复调用——如果某工具已经返回了有用的数据，就用这些数据回答\n6. 最多可以执行 8 步，但请尽量在 3 步内完成\n7. 如果工具返回了错误，告诉我错误内容即可，不要反复重试同一个工具"` |
| **触发时机** | 每次进入 `_process_with_multi_step()` 多步循环时，作为第一条 system message |

**🔍 作用详解：**
这是**多步工具调用的核心控制提示词**。它给 LLM 设定了 7 条操作规则，解决 LLM 在多步循环中常见的 4 个问题：
- **规则 1,3,6** — 防止 LLM 过度调用工具（本来一步就能回答的问题，LLM 偏要调 5 个工具）
- **规则 4** — 防止 LLM 视而不见工具返回的数据，继续要求调新工具
- **规则 5** — 防止 LLM 重复调用同一个工具（如连续 5 次调用 `nl2sql`）
- **规则 7** — 防止 LLM 在工具报错时反复重试

---

#### 8.3.3 强制总结指令

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/coordinator.py:227-229`](../src/agents/coordinator.py)，`_process_with_multi_step()` 方法内 |
| **完整文本** | `"【系统提示】你已经执行了多步工具调用，现在信息已经足够。请立即根据已有信息给出最终回答，不要再调用任何工具。"` |
| **触发时机** | 步骤数 ≥ 4 时自动注入到 messages 中，替换 tools 参数为 None |

**🔍 作用详解：**
这是一个**安全阀提示词**。当多步循环运行到第 4 步及以上时，系统判断 LLM 可能陷入了"调工具上瘾"状态（不断调工具但不给出最终回答）。此时系统自动移除了所有工具（把 `tools` 参数设为 `None`），强制 LLM 只能直接回答。这个机制防止了无限循环或过多的工具调用。

---

#### 8.3.4 重复工具警告

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/coordinator.py:271-274`](../src/agents/coordinator.py)，`_process_with_multi_step()` 方法内 |
| **完整文本** | `"【注意】你已经连续两次调用了 {tool_name} 工具。请立即根据已有信息给出最终回答，不要再调用这个工具。"`（运行时替换 `{tool_name}` 为实际工具名，如 `nl2sql`） |
| **触发时机** | 检测到 `called_tools_history` 中最后两次调用是同一个工具名时注入 |

**🔍 作用详解：**
这是多步循环中的**重复检测惩罚机制**。如果 LLM 在同一工具上连续调用了两次（如先调 `cave_query` 查通路，再调 `cave_query` 查同样的东西），系统判定 LLM 在做无用功，强制要求它直接回答。这避免了 LLM 在同一个工具上反复调用浪费时间和 token。

---

#### 8.3.5 数据源提示（注入到用户查询）

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/coordinator.py:393-398`](../src/agents/coordinator.py)，`process_query()` 方法内 |
| **完整文本** | 四个变体：`" 【使用本地 MySQL 数据库查询】"`、`" 【通过 FlyWire CAVE API 实时查询】"`、`" 【生成 Brian2 仿真】"`、`" 【3D 可视化】"` |
| **触发时机** | 当用户在前端手动选择数据源（MySQL/CAVE/Simulation/Viz3D），且不是"auto"时，对应的提示词被追加到查询末尾 |

**🔍 作用详解：**
这是**前端用户选择 → 后端 LLM 路由的桥接提示词**。用户在 Streamlit UI 的 radio 按钮选择了数据源（如 MySQL），这个选择通过 `source` 参数传递给 Coordinator，Coordinator 然后把这个选择以提示词的形式注入到用户查询中，让 LLM 知道应该使用哪个数据源。注意这里用的是"提示"而非"强制"——LLM 仍然可以自行决定走哪条路，只是有了倾向性信息。

---

### 8.4 FlyWireAgent 提示词体系

#### 8.4.1 `_nl_wrap()` — 自然语言包装提示词

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/flywire_agent.py:33-41`](../src/agents/flywire_agent.py)，`_nl_wrap()` 方法 |
| **完整文本** | 系统：`"你是一位果蝇神经科学 AI 助手，用自然语言解释查询结果。"`；用户：`"用户问题：{task}\n\n系统查询到以下结果：{hint_text}\n{raw_data}\n\n请用自然语言回答用户，解释数据含义，语气专业、简洁。"` |
| **触发时机** | FlyWireAgent 的每个分支执行完毕后（仿真、CAVE 查询、3D、上下游等），都用此方法将原始数据包装为自然语言 |

**🔍 作用详解：**
这是"模式 C"在 FlyWire 链路中的实现。它是 FlyWireAgent 的**唯一出口**——所有 7 个执行分支最终都调用这个方法。`system_hint` 参数（如 "(CAVE/FlyWire 实时查询)"、"(下游连接查询)"）会被插入到 `{hint_text}` 位置，让 LLM 知道数据来源。这个方法将原始工具输出（如 JSON 列表、数据库行）转化为用户可读的自然语言回答。

---

#### 8.4.2 7 种 `system_hint` 变体

| # | 触发分支 | 提示文本 | 作用 |
|---|---------|---------|------|
| 1 | CAVE 查询 | `"(CAVE/FlyWire 实时查询)"` | 告诉 LLM 数据来自实时 CAVE API |
| 2 | 3D 可视化 | `"(3D 可视化结果)"` | 标注 3D 数据来源 |
| 3 | Neuroglancer | `""`（空） | Neuroglancer 链接无需额外说明 |
| 4 | 下游连接 | `"(下游连接查询)"` | 区分上下游方向 |
| 5 | 上游连接 | `"(上游连接查询)"` | 同上 |
| 6 | 仿真 | `"(Brian2 仿真, 模型: {model_type})"` | 告知使用的仿真模型类型 |
| 7 | 基本信息 | `"(神经元基本信息)"` | 基础信息查询 |

**🔍 作用详解：**
这些 `system_hint` 是轻量级的**上下文标签**，帮助 LLM 理解它正在处理什么类型的数据。比如仿真结果如果没有 `"(Brian2 仿真, 模型: izhikevich)"` 这个标签，LLM 可能不知道这些电压曲线是从仿真生成的。

---

### 8.5 ChatAgent 提示词体系

#### 8.5.1 系统提示词（settings.SYSTEM_PROMPT + 规则注入）

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/chat_agent.py:80-85`](../src/agents/chat_agent.py)，`execute()` 方法 |
| **完整文本** | `settings.SYSTEM_PROMPT`（"你是一位果蝇神经科学 AI 专家..."）+ `"\n\n【任务规则】\n" + rules_text`（如有规则） |
| **触发时机** | 每次 ChatAgent 处理查询时 |

**🔍 作用详解：**
ChatAgent 的基础身份来自全局 `settings.SYSTEM_PROMPT`。与 NeuroscienceAgent 不同的是，ChatAgent 还从 `RuleStore` 检索"chat"类型的规则并注入 prompt。这意味着可以通过修改 [`docs/task_rules.md`](../docs/task_rules.md) 来动态调整 ChatAgent 的行为规则，无需改代码。

#### 8.5.2 消息组装（RAG 上下文 + 历史 + 用户输入）

| 项目 | 内容 |
|------|------|
| **位置** | [`src/agents/chat_agent.py:93-94`](../src/agents/chat_agent.py)，`execute()` 方法 |
| **完整文本** | `full_messages = [system_prompt] + extra_context + self._truncate_history() + [{"role": "user", "content": task}]` |
| **触发时机** | 每次 ChatAgent 调用 LLM 前 |

**🔍 作用详解：**
这是 ChatAgent 的**完整消息组装逻辑**。`extra_context` 来自 `ContextBuilder.build()`（三源 RAG 检索结果），`_truncate_history()` 来自基类的 token 预算控制。组装顺序是：身份提示词 → RAG 检索结果（作为 system 消息）→ 最近的对话历史 → 当前用户问题。RAG 检索结果以 system 角色而非 user 角色注入，这样 LLM 理解这些是"背景信息"而非"新的用户输入"。

---

### 8.6 `ContextBuilder` 三源 RAG 提示词体系（5 个提示词）

#### 8.6.1 记忆上下文

| 项目 | 内容 |
|------|------|
| **位置** | [`src/retrieval/context_builder.py:108-109`](../src/retrieval/context_builder.py)，`build()` Source 1 |
| **完整文本** | `"【与当前问题相关的历史讨论】\n"` + memory_snippets（用 `\n---\n` 连接） |
| **触发时机** | 当 `MemoryStore.query()` 返回相关历史对话时 |

**🔍 作用详解：**
从 ChromaDB 的 `conversation_history` 集合中检索与当前查询语义相近的历史对话。检索结果用"【与当前问题相关的历史讨论】"标签包裹，让 LLM 知道这是历史上下文而非当前输入。

#### 8.6.2 代码上下文

| 项目 | 内容 |
|------|------|
| **位置** | [`src/retrieval/context_builder.py:113-123`](../src/retrieval/context_builder.py)，`build()` Source 2 |
| **完整文本** | `"【相关项目代码片段】\n\n### {type} \`{name}\`\n**文件**: \`{path}\`（行 {start}-{end}）\n\`\`\`python\n{content}\n\`\`\`"` |
| **触发时机** | 当 `CodeRetriever.query()` 返回相关代码块时 |

**🔍 作用详解：**
从 ChromaDB 的 `project_code_ast` 集合中检索与用户问题相关的 Python 代码片段。这些代码块是通过 AST 解析 `.py` 文件按函数/类切分的。每个片段包含文件路径和行号，LLM 引用代码时需要注明来源。

#### 8.6.3 Schema 上下文

| 项目 | 内容 |
|------|------|
| **位置** | [`src/retrieval/context_builder.py:128-136`](../src/retrieval/context_builder.py)，`build()` Source 3 |
| **完整文本** | `"【相关数据库表结构】\n\n### 表: \`{table}\`（{n} 个字段）\n{content}"` |
| **触发时机** | 当用户输入包含 DB 关键词（SQL/查询/表/字段/MySQL/数据库等）且 `db_schema_indexer` 配置了时 |

**🔍 作用详解：**
第三个 RAG 源，从 ChromaDB 的 `database_schema` 集合中检索相关的 MySQL 表结构。仅当用户输入包含预定义的 DB_KEYWORDS（如"SQL"、"查询"、"表结构"）时触发，避免不必要的检索。

#### 8.6.4 SQL 生成指令

| 项目 | 内容 |
|------|------|
| **位置** | [`src/retrieval/context_builder.py:139-147`](../src/retrieval/context_builder.py)，`build()` 条件块内 |
| **完整文本** | `"请基于上述【数据库表结构】，生成准确的 MySQL 查询语句。确保：\n- 字段名和表名与上述结构完全一致\n- 使用合理的 JOIN 条件\n- 添加必要的注释\n- 如果用户需求不明确，请先列出需要确认的假设"` |
| **触发时机** | 当 Schema 上下文被添加后立即触发 |

**🔍 作用详解：**
这是一个**情境触发指令**——只有在 Schema 上下文被检索到时才会被加入。它引导 LLM 基于刚检索到的表结构生成 SQL 查询，而不是基于 LLM 自身的训练记忆。

#### 8.6.5 防幻觉指令

| 项目 | 内容 |
|------|------|
| **位置** | [`src/retrieval/context_builder.py:150-155`](../src/retrieval/context_builder.py)，`build()` 末尾 |
| **完整文本** | `"请根据提供的对话历史、代码片段和数据库结构回答用户的问题。如果引用了代码，请注明来源文件路径。如果不确定，请如实说明。"` |
| **触发时机** | 每次 `build()` 调用时，作为最后一条 context message 追加 |

**🔍 作用详解：**
这是三源 RAG 的**安全底线提示词**。它要求 LLM 三点：① 仅基于提供的上下文回答（不要自由发挥）；② 引用代码需要注明来源（可追溯）；③ 不确定就说不确定（不要编造）。这是对抗 LLM 幻觉的关键指令。

---

### 8.7 工具定义 [`src/tools/definitions.py`](../src/tools/definitions.py)（6 个 Function Calling 工具描述）

> 这些工具定义以 OpenAI Function Calling 格式传入 LLM，作为 `tools` 参数。LLM 看到这些描述后，选择最合适的工具并提取参数。

| 工具名 | LLM 看到的描述 | 关键参数 | 用途 |
|--------|--------------|---------|------|
| `nl2sql` | "将自然语言转换为 MySQL SQL 查询语句，在本地 flywire 数据库执行。适用：简单计数、筛选、统计等。⚠️ 如果用户选择的是 CAVE 模式，跨脑区查询必须用 cave_query。" | `query`（用户原文） | 数据库查询 |
| `flywire_query` | "通过 FlyWire API 查询神经元的上下游连接、获取位置信息或生成 Neuroglancer 可视化链接。注意：如果只是查数据库中的数据，请用 nl2sql 工具。" | `action`（枚举：downstream/upstream/neuroglancer/info），`neuron_id` | CAVE 连接查询 |
| `run_simulation` | "为指定神经元生成 Brian2 仿真代码并执行。用户问题中包含'仿真'、'模拟'、'运行'等关键词时使用。" | `neuron_id`，`model_type`（枚举：lif/izhikevich/adex） | Brian2 仿真 |
| `cave_query` | "【脑区通路专用】通过 FlyWire CAVE API 实时查询跨脑区通路和脑区分布。'XX到XX脑区的通路/通路数/连接有多少'这类问题必须用此工具。" | `query`（用户原文） | CAVE 通路查询 |
| `visualize_neuron` | "用 fafbseg/Navis 渲染真实 FlyWire 形态，不生成随机演示数据。" | `neuron_id/root_ids`、`mode`、`dataset`、`materialization`、`lod`、`mirror`、`include_brain`、`neuropils` | 2D/3D 可视化 |
| `chat` | "通用聊天工具，用于回答神经科学知识问答、概念解释、一般性问题等。当用户的问题不涉及数据库查询、FlyWire 连接组或仿真时使用此工具。" | `message`（用户原文） | 通用聊天 |

**🔍 作用详解：**
这 6 个工具定义是 Function Calling 机制的**核心路由配置**。每个工具包含三个关键部分：
1. **name** — 工具的唯一标识，LLM 在响应中引用这个名字
2. **description** — LLM 看到的最重要的信息。好的 description 能让 LLM 准确判断何时使用该工具。注意描述中有交叉引用（如 `flywire_query` 提示"请用 nl2sql 工具"），帮助 LLM 区分相似工具
3. **parameters** — JSON Schema 格式的参数定义。LLM 从这里知道需要提取哪些参数、参数的类型和可选值（如 `model_type` 的枚举值 `lif`/`izhikevich`/`adex`）

**❌ 如果描述不准确：** LLM 会选错工具（如把数据库查询路由到 `flywire_query`，或把 CAVE 通路查询路由到 `nl2sql`）。

---

### 8.8 `get_chat_system_prompt()` — 已定义但未使用的提示词

| 项目 | 内容 |
|------|------|
| **位置** | [`src/llm/prompts.py:117-141`](../src/llm/prompts.py)，函数 |
| **完整文本** | 约 800 字的三源信息 RAG 回答提示词，包含信息来源说明、回答要求、不确定处理、安全约束 |
| **触发时机** | ⚠️ **当前未在任何代码中调用**。这是一个预定义的 RAG 回答提示词模板，但实际 ChatAgent 使用的是 `settings.SYSTEM_PROMPT` + `ContextBuilder.build()` 的组合方式 |
| **状态** | 🟡 保留但未使用。如果想要替换 ChatAgent 当前的 system prompt 构建方式，可以直接用此函数 |

**🔍 作用详解：**
这个函数是一个**备用的 RAG 回答提示词**，比 `settings.SYSTEM_PROMPT` 更详细、约束更多。它明确给出了三源信息（对话历史、项目代码、数据库结构）以及详细的回答要求。但它被设计为独立函数，从未被任何代码调用。当前 ChatAgent 使用的是更轻量的方式（`settings.SYSTEM_PROMPT` + `ContextBuilder` 动态构建）。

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
| `_awaiting_response` | bool | False | 是否等待 AI 响应 | [`app.py`](../ui/app.py) 输入后 |
| `_stop_requested` | bool | False | 是否请求停止生成 | 停止按钮 |
| `conversations_loaded` | bool | False | 是否已加载持久化对话 | [`app.py`](../ui/app.py) |

---

## 10. 与主流 AI 的差距分析

### 10.1 已具备的能力（对标主流 AI）

| 能力 | 当前状态 |
|------|---------|
| 多轮对话 | ✅ 有（对话历史 + MemoryStore） |
| 意图识别 | ✅ 有（LLM Function Calling） |
| 多工具调用 | ✅ 有（6 个工具定义 + 多步循环） |
| RAG 检索 | ✅ 有（三源检索） |
| 自然语言输出 | ✅ **本轮新增**（所有 Agent 都有 NL 包装） |
| 中英文切换 | ✅ 有（i18n + 侧边栏按钮） |

### 10.2 与主流 AI 的核心差距

| # | 差距 | 当前状态 | 主流 AI 的做法 | 影响程度 |
|---|------|---------|--------------|---------|
| 1 | **流式输出未启用** | SSE 端点已实现，前端未使用 | ChatGPT 逐 token 显示 | ⭐⭐⭐ |
| 2 | **多步工具调用效率** | 已有（最大 8 步），但 LLM 有时会重复调同一工具 | 重复工具检测 + 步骤≥4 强制总结已实现 | ⭐⭐ |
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
| **P0** | **多步工具调用优化** | 2-3 天 | 已实现基础多步循环（最大 8 步），但 LLM 决策质量不够稳定，需要优化工具选择逻辑 |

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

建议聚焦 **P0 的三项**：

1. **流式输出** — 逐 token 打印的效果非常加分，能直观看到 AI 在"思考"
2. **对话窗口管理** — 防止长对话时 token 超预算导致出错，是基础技术债
3. **多步工具调用优化** — 已实现基础循环，但 LLM 有时会重复调用同一工具或选错工具，需优化提示词和工具选择逻辑

如果 P0 都做完还有时间，**监控日志（P1）** 最值得做——打开日志面板，展示每次 LLM 调用的耗时和费用，能直观体现系统的工作量。

---

## 12. 可精简/非重点内容清单

> 以下内容在当前项目中可以考虑精简或删除，按保留价值从低到高排序。

### 12.1 🔴 建议删除（与核心功能无关）

| 项目 | 文件路径 | 删除理由 | 影响 |
|------|---------|---------|------|
| **旧测试脚本**（16个） | `scripts/test_cave_full.py` 等 | 批量测试历史遗留文件，核心功能已由功能测试覆盖 | 无影响 |
| **旧生成的仿真文件** | `data/output/simulation_*.py`（100+个） | 每次运行生成的临时文件，对项目无意义 | 无影响 |
| **报告图表脚本** | `scripts/report_charts.py` | 独立的一次性数据分析脚本，与核心链路无关 | 无影响 |
| **临时调试文件** | `tmp_db_check.py`, `tmp_positions.py`, `tmp_test_3d.py` | 临时代码，无保留价值 | 无影响 |
| **检查脚本** | `scripts/check_all.py`, `scripts/verify_fixes.py`, `scripts/_add_idx_post.py` | 一次性调试/修复脚本 | 无影响 |
| **添加索引脚本** | `scripts/index_and_query.py` | ChromaDB 索引脚本，功能已集成到 main.py index 命令 | 无影响 |

### 12.2 🟡 可归档（不删但可移出主目录）

| 项目 | 路径 | 理由 |
|------|------|------|
| **归档的旧代码** | `_archived/` | 已标注废弃，保留作参考但不影响主流程 |
| **旧的 Chroma 数据** | `chroma_memory/`（根目录） | 根目录有 `chroma_memory/` 和 `data/chroma/` 两套 Chroma 数据，根目录的可能是旧版 |
| **旧的 dev 测试数据** | `dev_chroma_test/` | 开发测试遗留目录 |
| **benchmark 工具** | `tools/benchmark.py` | 独立性能测试工具，与业务无关 |
| **3D 查看工具** | `tools/show_3d.py` | 独立工具，无核心调用 |

### 12.3 🟢 可优化（功能保留但可精简实现）

| 项目 | 当前状态 | 优化建议 |
|------|---------|---------|
| **visualization_3d.py** | 4 种 3D 渲染模式（enhanced/webgl/multi/webgl2）+ 4 个函数直接连 MySQL | 保留 1-2 种模式，MySQL 查询改用 SQLExecutor |
| **flywire_agent.py** 中 100+ 行 if/else | 7 个分支的硬编码关键词匹配 | 可用配置表替代 |
| **Multi-step system prompt** | 硬编码在 coordinator.py 中 | 可移至 prompts.py 统一管理 |
| **data/visualizations/** | 50+ 个历史 3D HTML 文件 | 定期清理或运行时生成不持久化 |
| **logs/neurosystem.log** | 仅含旧版日志（1月数据） | 配置日志轮转策略 |

---

## 13. 神经科学家需求与项目功能匹配

### 13.1 果蝇神经科学家的典型需求

根据果蝇连接组学研究（特别是基于 FlyWire 平台）的常见工作流，神经科学家的需求可分为以下层级：

| 需求层级 | 典型需求 | 频率 | 重要性 |
|---------|---------|:---:|:-----:|
| **L1 基础查询** | 查神经元 ID 的上下游连接、递质类型、脑区位置 | 每天 | ⭐⭐⭐ |
| **L2 通路分析** | 分析 A→B 脑区通路的突触强度、途经神经元 | 每天 | ⭐⭐⭐ |
| **L3 数据统计** | 按递质/脑区统计神经元数量、连接分布 | 每周 | ⭐⭐⭐ |
| **L4 可视化** | 查看神经元 3D 形态、连接网络、突触分布 | 每周 | ⭐⭐ |
| **L5 仿真验证** | 基于真实连接数据运行神经回路仿真 | 每月 | ⭐⭐ |
| **L6 批量分析** | 批量查询多个神经元、比较不同脑区 | 每月 | ⭐⭐ |

### 13.2 项目功能匹配度

| 需求 | 项目对应功能 | 链路 | 匹配度 |
|------|------------|------|:-----:|
| 查上下游连接 | `flywire_service.get_upstream/downstream_partners()` | CAVE 链路 | ✅ 完全覆盖 |
| 查神经元位置/信息 | `flywire_service.get_neuron_info/location()` | CAVE 链路 | ✅ 完全覆盖 |
| 查递质类型 | NL2SQL（MySQL `neurons.nt_type`）+ CAVE NT 分布 | NL2SQL + CAVE | ✅ 完全覆盖 |
| 脑区通路分析 | `flywire_service.query_neuropil_pathway()` | CAVE 链路 | ✅ 完全覆盖 |
| 神经递质分布 | `flywire_service.query_neuropil_nt_distribution()` | CAVE 链路 | ✅ 完全覆盖 |
| 按条件统计 | NL2SQL（MySQL `COUNT/WHERE/GROUP BY`） | NL2SQL | ✅ 完全覆盖 |
| 3D 神经元形态 | `visualization_3d.visualize_neuron_mesh()` | 3D 链路 | ✅ 已实现 |
| 3D 连接网络 | `visualize_neuron_connectivity()` 系列 | 3D 链路 | ⚠️ 依赖 MySQL |
| 仿真运行 | Brian2 代码生成 + 执行 | 仿真链路 | ✅ 已实现 |
| Neuroglancer 查看 | `flywire_service.get_neuroglancer_url()` | CAVE 链路 | ✅ 已实现 |

### 13.3 ⭐ 3D 可视化需求深度分析

> 这是你重点关注的领域。下面列出果蝇神经科学家对 3D 可视化的具体需求，以及项目的实现情况。

#### 需求 1：查看单个神经元的完整 3D 形态

| 项目 | 内容 |
|------|------|
| **科学家需求** | 输入一个 root_id，看到该神经元的完整 3D 形态（网格/skeleton），能旋转、缩放 |
| **当前实现** | `visualize_neuron_mesh()` — 通过 CAVE 获取网格数据，用 Plotly/trimesh 渲染 |
| **数据源** | CAVEclient（实时） |
| **匹配度** | ✅ **已满足** |
| **欠缺** | 加载速度较慢（需下载网格数据），无 skeleton 叠加显示 |

#### 需求 2：查看神经元的突触分布

| 项目 | 内容 |
|------|------|
| **科学家需求** | 在 3D 视图中看到该神经元的所有突触位点（pre/post 分开标记） |
| **当前实现** | `visualize_neuron_synapses_3d()` — 标记突触位置 |
| **数据源** | CAVEclient（实时） |
| **匹配度** | ✅ **已满足** |
| **欠缺** | 突触数量大时渲染卡顿，无递质类型着色区分 |

#### 需求 3：查看多个神经元的连接网络

| 项目 | 内容 |
|------|------|
| **科学家需求** | 给定一个中心神经元，在 3D 空间中看到它连接的所有上下游伙伴，连线表示连接 |
| **当前实现** | `visualize_neuron_connectivity()` / `visualize_connectivity_enhanced()` / `visualize_connectivity_webgl()` |
| **数据源** | CAVE（坐标）+ MySQL（连接数据） |
| **匹配度** | ⚠️ **部分满足** |
| **关键问题** | **这些功能依赖 MySQL**。没有 MySQL 时无法获取连接数据，只能 fallback 到 demo 模式 |
| **解决方向** | 将 MySQL 连接查询改为 CAVE API 查询（`get_upstream/downstream_partners()`），消除 MySQL 依赖 |

#### 需求 4：按递质类型着色

| 项目 | 内容 |
|------|------|
| **科学家需求** | 在连接网络中，按 GABA/ACH/GLUT 等递质类型给节点着色 |
| **当前实现** | `visualize_connectivity_enhanced()` 中已有按 `nt_type` 着色的逻辑 |
| **数据源** | MySQL `neurons.nt_type` 或 CAVE |
| **匹配度** | ✅ **已满足** |
| **欠缺** | 颜色映射固定（硬编码），不支持用户自定义调色板 |

#### 需求 5：交互式查看（旋转/缩放/hover 显示信息）

| 项目 | 内容 |
|------|------|
| **科学家需求** | 像 Neuroglancer 一样在浏览器中交互查看，hover 显示神经元 ID/类型 |
| **当前实现** | 所有 3D 图都使用 Plotly 生成 `.html` 文件，支持完整的交互操作 |
| **数据源** | — |
| **匹配度** | ✅ **已满足** |
| **欠缺** | 不如 Neuroglancer 流畅，缺少图层控制和书签功能 |

#### 需求 6：导出高清图片用于论文

| 项目 | 内容 |
|------|------|
| **科学家需求** | 将 3D 可视化结果导出为高清 PNG/SVG 图片，用于论文发表 |
| **当前实现** | ❌ **未实现** |
| **匹配度** | ❌ **缺失** |
| **建议** | 在 UI 中添加"导出图片"按钮，使用 Plotly 的 `fig.write_image()` |

#### 需求 7：直接跳转到 Neuroglancer

| 项目 | 内容 |
|------|------|
| **科学家需求** | 不需要在本地渲染，直接生成 Neuroglancer 链接跳转到 Web 查看 |
| **当前实现** | `flywire_service.get_neuroglancer_url()` 已实现 |
| **数据源** | CAVEclient |
| **匹配度** | ✅ **已满足** |
| **欠缺** | 当前 3D 链路不主动返回 Neuroglancer 链接，需用户明确要求 |

### 13.4 当前 3D 可视化的问题总结

| # | 问题 | 严重度 | 影响范围 | 修复难度 |
|---|------|:-----:|---------|:-------:|
| 1 | **4 个可视化函数直接连接 MySQL**，无 MySQL 时不可用 | 🔴 | 需求 3 | 低（改用 CAVE API） |
| 2 | 同一个功能有 4 种实现（enhanced/webgl/multi/webgl2），代码重复严重 | 🟡 | 维护 | 中（合并为 1-2 种） |
| 3 | 无图片导出功能（论文用） | 🟢 | 需求 6 | 低（加一行 `write_image`） |
| 4 | 渲染大量突触时卡顿 | 🟢 | 需求 2 | 中（WebGL 优化） |
| 5 | 每次查询都实时调用 CAVE API，无缓存 | 🟢 | 需求 1-5 | 中（加 LRU 缓存） |



