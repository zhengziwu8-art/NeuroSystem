# NeuroSystem 模块化验证工具集

> 本目录包含模块化验证脚本，用于快速定位每个模块的问题，避免每次调试都跑完整链路 `main.py`。
>
> **与 `tests/` 的关系**：
> - `tests/` — pytest 单元测试，**mock 隔离**，快且可重复，适合 CI/自动化
> - `dev_verification/` — 快速检查脚本，**调真实服务**，适合开发调试时手动验证
> - `run_all.py` 会同时运行两者并汇总结果

---

## 目录结构

```
dev_verification/
├── README.md                          # 本文件
├── __init__.py                        # 包初始化
├── run_all.py                         # 一键运行所有验证脚本 + pytest
├── evaluation_set.py                  # NL2SQL 评测集（18 条 ground-truth）
├── verify_imports.py                  # ① 模块导入检查
├── verify_llm.py                      # ② LLM 客户端检查
├── verify_simulation_runner.py        # ③ 仿真运行器检查
├── verify_neuroscience_agent.py       # ④ NL2SQL Agent 检查
├── verify_coordinator.py              # ⑤ 协调器集成检查
├── verify_nl2sql_accuracy.py          # ⑥ NL2SQL 准确率评测
├── ANALYSIS.md                        # 项目质量分析报告
├── LEARNING_ROADMAP.md                # 学习路线与进阶建议
└── PROJECT_SUMMARY.md                 # 项目架构完整总结
```

> **已删除**（功能被 `tests/` 完全覆盖）：
> - ~~`verify_sql_executor.py`~~ → 改用 `pytest tests/test_sql_executor.py`
> - ~~`verify_memory_store.py`~~ → 改用 `pytest tests/test_memory_store.py`

---

## 各脚本作用详解

### ① `verify_imports.py` — 模块导入完整性检查

| 项目 | 说明 |
|------|------|
| **检查目标** | 确保核心模块的 import 链路畅通 |
| **检查方式** | 使用 `importlib.import_module()` 依次导入 6 个核心模块 |
| **覆盖模块** | `src.llm.client`, `src.services.sql_executor`, `src.services.simulation_runner`, `src.agents.neuroscience_agent`, `src.agents.coordinator`, `src.retrieval.memory_store` |
| **失败原因示例** | 缺少依赖包（如 `openai`、`pymysql`、`chromadb`）、语法错误、循环导入 |
| **运行** | `python dev_verification/verify_imports.py` |

---

### ② `verify_llm.py` — LLM 客户端基础验证

| 项目 | 说明 |
|------|------|
| **检查目标** | `LLMClient` 能否正常实例化，核心方法是否存在 |
| **检查方式** | 获取全局单例，验证是否为 `LLMClient` 实例；检查是否存在 `generate()`, `chat()`, `detect_intent()` 三个方法 |
| **不涉及** | 实际网络调用（不发送 API 请求） |
| **失败原因示例** | `settings` 缺少必要配置项、OpenAI SDK 未安装 |
| **运行** | `python dev_verification/verify_llm.py` |

---

### ③ `verify_simulation_runner.py` — 仿真运行器验证

| 项目 | 说明 |
|------|------|
| **检查目标** | `SimulationRunner` 能否正常写入文件并在隔离命名空间中执行 Python 代码 |
| **检查方式** | 写入一个简单的 `print('hello_sim')` 文件 → 捕获 stdout |
| **不涉及** | Brian2 库（仅验证 exec 执行框架本身） |
| **失败原因示例** | `output/` 目录不可写 |
| **运行** | `python dev_verification/verify_simulation_runner.py` |

---

### ④ `verify_neuroscience_agent.py` — NL2SQL Agent 烟雾测试

| 项目 | 说明 |
|------|------|
| **检查目标** | `NeuroscienceAgent` 的完整执行路径（get_db_schema → LLM 生成 SQL → 提取 SQL） |
| **检查方式** | 传入自然语言查询，验证返回 `success=True` 且 `sql` 为合法 SELECT 语句 |
| **涉及依赖** | `pymysql`（获取 schema）、DeepSeek API（生成 SQL） |
| **注意** | 该脚本实际调用 DeepSeek API，需要有效的 `DEEPSEEK_API_KEY` |
| **失败原因示例** | 数据库连接失败、API 密钥无效、LLM 返回非 SQL 内容 |
| **运行** | `python dev_verification/verify_neuroscience_agent.py` |

---

### ⑤ `verify_coordinator.py` — 协调器集成验证（真实 API）

| 项目 | 说明 |
|------|------|
| **检查目标** | `Coordinator` 初始化 → Function Calling 路由 → Agent 执行 → 自省循环 的完整链路 |
| **检查方式** | 创建 `Coordinator` 实例 → 调用 `get_agent_status()` → 执行一次 `process_query()` 并验证返回 `success` |
| **涉及依赖** | DeepSeek API（intent detection + 下游 Agent） |
| **注意** | 该脚本**实际调用 DeepSeek API 和数据库**，区别于 `tests/test_coordinator.py`（使用 mock 隔离） |
| **失败原因示例** | API 超时、数据库连接失败、Agent 内部异常 |
| **运行** | `python dev_verification/verify_coordinator.py` |

---

### ⑥ `verify_nl2sql_accuracy.py` — NL2SQL 准确率评测

| 项目 | 说明 |
|------|------|
| **检查目标** | 使用 `evaluation_set.py` 中的 18 条 ground-truth 查询对，量化 NL2SQL 准确率 |
| **检查方式** | 逐条调用 NeuroscienceAgent → 对比 SQL 关键词 + 执行结果 |
| **输出** | 分层准确率报告（count/enum/filter/join/aggregate/edge） |
| **涉及依赖** | DeepSeek API + MySQL |
| **运行** | `python dev_verification/verify_nl2sql_accuracy.py` |
| **快速模式** | `python dev_verification/verify_nl2sql_accuracy.py --mode keyword`（仅匹配 SQL 关键词，不执行） |

---

### `evaluation_set.py` — NL2SQL 评测数据集

| 项目 | 说明 |
|------|------|
| **作用** | 18 条人工标注的"自然语言 → 预期 SQL → 预期结果"对，分 6 个类别 |
| **使用** | 被 `verify_nl2sql_accuracy.py` 自动加载，也可独立查看：`python dev_verification/evaluation_set.py` |

---

### `run_all.py` — 批量运行器

| 项目 | 说明 |
|------|------|
| **作用** | 分两阶段执行：① dev_verification 下的所有验证脚本 ② `tests/` 下的 pytest 单元测试 |
| **输出** | 每个模块的详细日志 + 最终汇总表 |
| **运行** | `python dev_verification/run_all.py` |
| **注意** | 会实际调用 DeepSeek API 和 MySQL，耗时约 2-3 分钟 |

---

## `tests/` 文件夹说明

| 文件 | 测试目标 | 方式 |
|------|---------|------|
| `test_sql_executor.py` | SQLExecutor 完整功能（安全拦截、mock 查询、格式化） | mock pymysql |
| `test_memory_store.py` | MemoryStore 完整功能（save/query/top-k/空集合） | 临时 Chroma 目录 |
| `test_retry.py` | retry 装饰器（重试成功、耗尽、未捕获异常、首次成功） | 纯函数 |
| `test_coordinator.py` | Coordinator 路由 + 自省循环 + 边界情况 | mock LLM + Agent |
| `conftest.py` | pytest 共享 fixture | — |

---

## 已知问题

### Windows 下 `test_memory_store.py` teardown 报错

运行 pytest 时 `test_memory_store.py` 可能报 `PermissionError`，这是 Windows 上 ChromaDB 临时目录清理的已知问题。**测试断言本身全部通过**（5 passed），错误仅发生在删除临时文件阶段，不影响测试结果。

## 预检查注意事项

1. **配置**：确保 `src/utils/config.py` 中的 `settings` 已正确加载 `.env` 文件。
2. **依赖**：以下包必须安装：
   - `openai`（LLM 客户端）
   - `pymysql`（数据库）
   - `chromadb`（记忆存储）
   - `sentence-transformers`（Chroma embedding，可选但建议）
3. **网络**：脚本 ④、⑤、⑥ 需要互联网连接以调用 DeepSeek API。
4. **数据库**：pytest 版的 SQLExecutor 测试不需要真实数据库（mock），但 dev_verification 的 ④、⑤、⑥ 需要 MySQL 连接配置正确。

---

## `tools/` 文件夹说明

```
tools/
└── benchmark.py          # 综合性能基准评测脚本
```

### `tools/benchmark.py` — 性能基准评测

| 项目 | 说明 |
|------|------|
| **作用** | 对整个系统进行性能摸底：测量 SQL 延迟、LLM 响应时间、NL2SQL 端到端耗时、系统资源占用 |
| **检查项目** | CPU / 内存 / IO、Chroma 数据库大小、SQL 查询延迟（COUNT、SELECT、DISTINCT）、LLM 简单对话延迟、Function Calling 路由延迟、NL2SQL 端到端延迟 |
| **运行** | `python tools/benchmark.py` |
| **输出** | 在终端打印 Markdown 格式的评测报告，包含每项指标的最小/最大/平均/中位数 |
| **注意事项** | 运行时会有真实 API 调用和数据库查询，耗时较长（约 30-60 秒）；不要在生产数据库上频繁运行 |

---

## QUICKSTART

### 场景一：快速定位模块问题

```bash
# 先做全量检查，看哪个模块报错
python dev_verification/run_all.py

# 如果某个模块报错，单独运行对应脚本获取详细信息
python dev_verification/verify_memory_store.py
python dev_verification/verify_sql_executor.py
```

### 场景二：修改某个模块后做回归验证

```bash
# 例如刚刚修改了 neuroscience_agent.py
python dev_verification/verify_neuroscience_agent.py
```

### 场景三：部署前全量验证

```bash
# 运行所有验证脚本
python dev_verification/run_all.py

# 运行性能基准
python tools/benchmark.py
```

### 场景四：排除网络/API 依赖的快速检查

```bash
# 只需要验证本地模块结构和基础功能是否正常
python dev_verification/verify_imports.py
python dev_verification/verify_llm.py
python dev_verification/verify_sql_executor.py
python dev_verification/verify_simulation_runner.py
```

---

## 故障排除

| 错误 | 可能原因 | 解决 |
|------|----------|------|
| `ModuleNotFoundError: No module named 'openai'` | 缺少依赖 | `pip install openai` |
| `pymysql.err.OperationalError` | 数据库未启动或配置错误 | 检查 `.env` 中的数据库配置 |
| `chromadb.errors.NoIndexingException` | Chroma 首次创建索引 | 自动处理，重试即可 |
| `openai.AuthenticationError` | API 密钥无效 | 检查 `DEEPSEEK_API_KEY` |
| `PermissionError: ...`（Windows） | 文件锁定 | 确保无其他进程占用 Chroma 数据库 |
