# NeuroSystem 模块化验证工具集

> 本目录包含模块化验证脚本，用于快速定位每个模块的问题，避免每次调试都跑完整链路 `main.py`。

---

## 目录结构

```
dev_verification/
├── README.md                          # 本文件
├── __init__.py                        # 包初始化
├── run_all.py                         # 一键运行所有验证脚本
├── verify_imports.py                  # ① 模块导入检查
├── verify_llm.py                      # ② LLM 客户端检查
├── verify_sql_executor.py             # ③ SQL 执行器检查
├── verify_memory_store.py             # ④ 记忆存储检查
├── verify_simulation_runner.py        # ⑤ 仿真运行器检查
├── verify_neuroscience_agent.py       # ⑥ NL2SQL Agent 检查
└── verify_coordinator.py              # ⑦ 协调器检查
```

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

### ③ `verify_sql_executor.py` — SQL 执行器安全验证

| 项目 | 说明 |
|------|------|
| **检查目标** | `SQLExecutor` 能否实例化，安全限制是否生效 |
| **检查方式** | 获取全局单例；传入 `DROP TABLE` 语句验证被拒绝（`success=False`） |
| **不涉及** | 实际的数据库连接（安全检查在调用 `execute()` 之前拦截） |
| **失败原因示例** | `pymysql` 未安装、`settings` 缺少数据库配置 |
| **运行** | `python dev_verification/verify_sql_executor.py` |

---

### ④ `verify_memory_store.py` — 记忆存储（Chroma）验证

| 项目 | 说明 |
|------|------|
| **检查目标** | `MemoryStore` 的 save / query 基本流程 |
| **检查方式** | 创建临时 Chroma 实例 → 写入一条对话 → 按语义检索 |
| **涉及依赖** | `chromadb`, `sentence-transformers`（或 Chroma 使用的 embedding 后端） |
| **失败原因示例** | `chromadb` 未安装、磁盘写入权限不足 |
| **运行** | `python dev_verification/verify_memory_store.py` |

---

### ⑤ `verify_simulation_runner.py` — 仿真运行器验证

| 项目 | 说明 |
|------|------|
| **检查目标** | `SimulationRunner` 能否正常写入文件并在隔离命名空间中执行 Python 代码 |
| **检查方式** | 写入一个简单的 `print('hello_sim')` 文件 → 捕获 stdout |
| **不涉及** | Brian2 库（仅验证 exec 执行框架本身） |
| **失败原因示例** | `output/` 目录不可写 |
| **运行** | `python dev_verification/verify_simulation_runner.py` |

---

### ⑥ `verify_neuroscience_agent.py` — NL2SQL Agent 烟雾测试

| 项目 | 说明 |
|------|------|
| **检查目标** | `NeuroscienceAgent` 的完整执行路径（get_db_schema → LLM 生成 SQL → 提取 SQL） |
| **检查方式** | 传入自然语言查询，验证返回 `success=True` 且 `sql` 为合法 SELECT 语句 |
| **涉及依赖** | `pymysql`（获取 schema）、DeepSeek API（生成 SQL） |
| **注意** | 该脚本实际调用 DeepSeek API，需要有效的 `DEEPSEEK_API_KEY` |
| **失败原因示例** | 数据库连接失败、API 密钥无效、LLM 返回非 SQL 内容 |
| **运行** | `python dev_verification/verify_neuroscience_agent.py` |

---

### ⑦ `verify_coordinator.py` — 协调器集成验证

| 项目 | 说明 |
|------|------|
| **检查目标** | `Coordinator` 初始化 → Function Calling 路由 → Agent 执行 → 自省循环 的完整链路 |
| **检查方式** | 创建 `Coordinator` 实例 → 调用 `get_agent_status()` → 执行一次 `process_query()` 并验证返回 `success` |
| **涉及依赖** | DeepSeek API（intent detection + 下游 Agent） |
| **注意** | 该脚本实际调用 DeepSeek API 和数据库 |
| **失败原因示例** | API 超时、数据库连接失败、Agent 内部异常 |
| **运行** | `python dev_verification/verify_coordinator.py` |

---

### `run_all.py` — 批量运行器

| 项目 | 说明 |
|------|------|
| **作用** | 按顺序执行上述所有 7 个验证脚本，汇总结果 |
| **输出** | 每个脚本的 stdout / stderr，末尾汇总 `OK` / `FAIL` 列表 |
| **运行** | `python dev_verification/run_all.py` |
| **注意** | 如果只想验证部分模块，可直接运行单个脚本，无需执行全部 |

---

## 预检查注意事项

1. **配置**：确保 `src/utils/config.py` 中的 `settings` 已正确加载 `.env` 文件。
2. **依赖**：以下包必须安装：
   - `openai`（LLM 客户端）
   - `pymysql`（数据库）
   - `chromadb`（记忆存储）
   - `sentence-transformers`（Chroma embedding，可选但建议）
3. **网络**：脚本 ⑥、⑦ 需要互联网连接以调用 DeepSeek API。
4. **数据库**：脚本 ③ 不需要真实数据库连接（仅验证安全检查），但脚本 ⑥、⑦ 需要 MySQL 连接配置正确。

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
