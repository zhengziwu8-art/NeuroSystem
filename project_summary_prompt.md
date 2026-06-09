# NeuroSystem 项目完整总结（供 AI 讨论用）

## 一、项目定位

**NeuroSystem** 是一个基于 **DeepSeek LLM** + **CAVEclient** + **Brian2** 的**神经科学 AI Agent 系统**，目标是通过自然语言对话完成果蝇连接组查询、神经仿真代码生成和 3D 可视化。

---

## 二、项目结构总览

```
NeuroSystem/
├── main.py                     # ⭐ 系统唯一入口 (CLI 网关)
├── init.py                     # ⭐ 初始化脚本 (创建目录/数据库/检查依赖)
├── requirements.txt            # 依赖清单
├── configs/config.yaml         # 📦 YAML 配置 (与 Settings 类重复)
├── templates/brian2_template.py # Brian2 模板之一 (与 code_generator.py 内模板重复)
├── 系统架构.mermaid             # 架构图文档
├── 修改建议.md                  # 开发笔记/原始设计思路
├── tokentest.py                # 🗑 测试 CAVE 连接的一次性脚本
│
├── src/
│   ├── __init__.py
│   ├── utils/
│   │   ├── config.py           # ⭐ 全局配置中心 (pydantic-settings, 加载 .env)
│   │   └── logger.py           # ⭐ 统一日志系统
│   ├── llm/
│   │   ├── api.py              # ⭐ FastAPI 后端网关 (查询/会话/3D可视化端点)
│   │   ├── client.py           # ⭐ LLM 客户端 (OpenAI SDK → DeepSeek)
│   │   ├── models.py           # 📦 LLM 数据模型 (意图识别/仿真请求等)
│   │   └── prompts.py          # ⭐ NL2SQL 系统提示词
│   ├── agents/
│   │   ├── base_agent.py       # 📦 Agent 抽象基类
│   │   ├── neuroscience_agent.py # ⭐ 当前唯一工作的 Agent (但只做 NL2SQL)
│   │   └── coordinator.py      # 📦 协调器 (薄包装)
│   ├── services/
│   │   ├── flywire_service.py   # ⭐ CAVEclient 封装 (上下游查询/坐标/Neuroglancer)
│   │   ├── parameter_mapping.py # ⭐ 突触数量→仿真权重映射
│   │   ├── code_generator.py    # ⭐ Brian2 代码生成器 (Jinja2模板)
│   │   └── visualization_3d.py  # 📦 3D 可视化 (Plotly 演示模式)
│   ├── tools/
│   │   ├── db_schema.py        # 📦 MySQL 表结构获取 (给 NL2SQL 用)
│   │   └── langchain_tools.py  # ⭐ 6个 LangChain 工具 (已定义但零接入!)
│   ├── schemas/models.py       # 📦 请求/响应数据模型
│   ├── database/db_manager.py  # 📦 SQLite 管理器 (已实现但未被流程调用)
│   ├── knowledge/
│   │   ├── vector_store.py     # 📦 ChromaDB 向量存储 (已初始化但空数据)
│   │   ├── retriever.py        # 🔧 SentenceTransformer 检索器
│   │   └── neuroscience_kb.py  # 🔧 CAVEclient 另一个包装 (与 flywire_service 重叠)
│   └── memory/
│       ├── short_term.py       # 📦 短期记忆 (deque, 已实现但无人用)
│       └── long_term.py        # 📦 长期记忆 (JSON持久化, 已实现但无人用)
├── ui/app.py                   # ⭐ Streamlit 前端 (DeepSeek 风格)
├── data/chroma/                # ChromaDB 持久化目录
├── data/output/                # 仿真代码输出目录
├── output/simulations/         # 另一处仿真代码输出
├── logs/                       # 日志
└── _others/                    # 🗑 实验性脚本 (与主线无关)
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

### 链路 3: LangChain 工具链（完全未接通）

```
src/tools/langchain_tools.py 定义了 6 个工具:
  - DownstreamPartnersTool    (查询下游神经元)
  - UpstreamPartnersTool      (查询上游神经元)
  - NeuronLocationTool        (获取神经元坐标)
  - GenerateSimulationTool    (生成 Brian2 代码) ← 有 bug
  - NeuroglancerLinkTool      (生成可视化链接)
  - LocalPathwayQueryTool     (本地 MySQL 脑区查询)
  
状态: get_all_tools() 从未被调用, 所有工具是空中楼阁
```

### 孤立模块（代码已写但无人调用）

```
√ src/memory/short_term.py     → ShortTermMemory
√ src/memory/long_term.py      → LongTermMemory
√ src/knowledge/vector_store.py → VectorStore (init.py 初始化但 Agent 不用)
√ src/knowledge/retriever.py   → VectorRetriever
√ src/knowledge/neuroscience_kb.py → NeuroDataProvider
√ src/database/db_manager.py   → DatabaseManager (init.py 初始化但流程不用)
```

---

## 四、健壮性问题清单

### 🔴 严重问题

| # | 问题 | 位置 |
|---|------|------|
| 1 | **API 密钥硬编码** | `src/utils/config.py:18` → `DEEPSEEK_API_KEY = "sk-d2bdda9c..."` |
| 2 | **MySQL 密码硬编码** | 3个位置: `config.py` / `db_schema.py` / `langchain_tools.py` 都有 `password="root123"` |
| 3 | **NeuroscienceAgent 名不副实** | 导入了全部服务但只用 NL2SQL，名字误导后续开发 |
| 4 | **LangChain 工具层零接入** | `langchain_tools.py` 6个工具代码完整但从未被调用 |

### 🟡 中等问题

| # | 问题 | 说明 |
|---|------|------|
| 5 | **配置系统混乱** | config.yaml / Settings类 / .env 三种来源，值互不一致 (yaml 写 gpt-4, Settings 写 deepseek-chat) |
| 6 | **导入路径混用** | neuroscience_agent.py 中既有相对导入又有绝对导入 |
| 7 | **GenerateSimulationTool 有 bug** | 参数传递不匹配 (`params` 参数被忽略)；访问不存在的 `circuit_data["neurons"]` |
| 8 | **LocalPathwayQueryTool 有死代码** | 大段三引号注释的旧代码未清理 |
| 9 | **硬编码路径** | VectorStore/DatabaseManager/Visualization3DService 都硬编码默认路径，未用 settings |

### 🟢 轻微问题

| # | 问题 |
|---|------|
| 10 | Brian2 模板重复 (templates/ 和 services/ 各有一份) |
| 11 | 零单元测试 |
| 12 | tokentest.py / _others/ 目录的开发残留 |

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
13. 添加测试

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
