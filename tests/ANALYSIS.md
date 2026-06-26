# 验证脚本分析与项目质量评估

> 本文档对当前 `dev_verification/` 下的所有脚本进行分类总结，
> 并评估哪些脚本能真正衡量项目质量，哪些仅做基础可用性检查，
> 最后给出提升质量评估能力的建议。

---

## 一、验证脚本分类总览

按验证深度将脚本分为三个层级：

| 层级 | 名称 | 验证性质 | 包含脚本 |
|------|------|----------|----------|
| L1 | **冒烟测试** (Smoke Test) | 仅检查「能否运行而不崩溃」 | `verify_imports`, `verify_llm`, `verify_sql_executor`, `verify_memory_store`, `verify_simulation_runner` |
| L2 | **集成测试** (Integration Test) | 检查组件间协同是否通畅 | `verify_neuroscience_agent`, `verify_coordinator` |
| L3 | **质量评测** (Quality Metric) | 衡量输出正确性、性能、稳定性 | ⚠️ 当前缺失 |

---

## 二、逐脚本分析

### L1 — 冒烟测试（基础可用性）

这些脚本的共同特点是：**只验证"不报错"，不验证"结果对不对"**。

#### 1. `verify_imports.py`

| 维度 | 评估 |
|------|------|
| **检查内容** | 6 个核心模块能否被 `import` |
| **通过标准** | `import_module()` 不抛出异常 |
| **能否衡量质量** | ❌ 不能。仅验证依赖安装和语法正确性 |
| **价值** | CI 中适合作为前置门禁（gate check），任何 import 失败后续测试全部阻塞 |

#### 2. `verify_llm.py`

| 维度 | 评估 |
|------|------|
| **检查内容** | `LLMClient` 能否实例化，`generate()` / `chat()` / `detect_intent()` 方法是否存在 |
| **通过标准** | `isinstance` 为真 + 三个 `hasattr` 为真 |
| **能否衡量质量** | ❌ 不能。不验证方法行为是否正确，也不调用 API |
| **不足** | 不检查 `get_tool_definitions()` 与 `detect_intent()` 的兼容性；不检查 prompt 模板是否有效 |

#### 3. `verify_sql_executor.py`

| 维度 | 评估 |
|------|------|
| **检查内容** | `SQLExecutor` 实例化 + 非 SELECT 语句被拒绝 |
| **通过标准** | `isinstance` 为真 + `execute("DROP TABLE")` 返回 `success=False` |
| **能否衡量质量** | ⚠️ 部分能。安全拦截是**质量属性**之一，但只测了一个负面 case |
| **不足** | 不测试正常 SELECT 的执行结果格式，不测试连接池行为，不测试超时处理 |

#### 4. `verify_memory_store.py`

| 维度 | 评估 |
|------|------|
| **检查内容** | Chroma 集合创建、`save()` 写入、`query()` 检索 |
| **通过标准** | `query()` 返回非空列表 |
| **能否衡量质量** | ❌ 不能。仅验证 Chroma 基本 CRUD 可用 |
| **不足** | 不验证语义检索的相关性（retrieval quality），不测试空集合行为，不测试重复写入去重 |

#### 5. `verify_simulation_runner.py`

| 维度 | 评估 |
|------|------|
| **检查内容** | 写入临时文件 → `exec()` 执行简单 print → 捕获 stdout |
| **通过标准** | `success=True` 且 `stdout` 包含 "hello_sim" |
| **能否衡量质量** | ❌ 不能。仅验证 exec 执行框架正常 |
| **不足** | 不测试 Brian2 仿真库是否可用（当前通过 `import brian2` 才能算真正可用），不测试错误代码的捕获和处理 |

---

### L2 — 集成测试（组件协同）

#### 6. `verify_neuroscience_agent.py`

| 维度 | 评估 |
|------|------|
| **检查内容** | 自然语言 → schema 获取 → LLM 生成 SQL → SQL 提取的完整链路 |
| **通过标准** | `success=True` 且 `sql` 为非空字符串 |
| **能否衡量质量** | ⚠️ 部分能。链路通畅是基础，但**SQL 语义正确性未验证** |
| **不足** | - 不验证生成的 SQL 是否符合预期（例如 `COUNT(*)` vs `SELECT *`） |
| | - 不验证 SQL 执行结果与用户问题是否匹配 |
| | - 不测试空结果时的反思循环是否正常工作 |
| | - 不测试 `-- NO_SQL` 兜底路径 |

#### 7. `verify_coordinator.py`

| 维度 | 评估 |
|------|------|
| **检查内容** | Coordinator 初始化 → `detect_intent` 路由 → Agent 执行 → 自省循环 |
| **通过标准** | `process_query()` 返回 `status="success"` |
| **能否衡量质量** | ⚠️ 部分能。全链路通畅，但路由准确性未知 |
| **不足** | - 不验证 intent 检测是否选对了 tool（例如 "有多少条连接" 应路由到 `nl2sql`，但脚本不检查选了哪个） |
| | - 不验证自省循环被触发时的行为 |
| | - 不测试 `_is_unsatisfactory` 的各个分支 |
| | - 不测试记忆保存和加载功能 |

---

### 三、各模块**真正**的质量指标

以下表格列出核心模块应有的质量衡量维度，以及当前覆盖情况：

| 模块 | 质量维度 | 可量化的指标 | 当前覆盖 |
|------|----------|-------------|---------|
| **LLM Client** | 意图识别准确率 | `detect_intent` 在已知查询集上的准确率（如 20 条测试查询，预期 tool 是否匹配） | ❌ |
| | 生成稳定性 | 相同 prompt 重复 5 次，结果是否一致（语义相似度） | ❌ |
| | 失败恢复 | API 超时/报错后 retry 是否生效 | ❌ |
| **NeuroscienceAgent** | NL2SQL 准确率 | 已知 10-20 条自然语言 → 预期 SQL 的精确/模糊匹配率 | ❌ |
| | SQL 可执行率 | 生成的 SQL 能成功执行的比例 | ❌ |
| | 结果正确性 | 执行结果与预期答案的对比（数值、文本） | ❌ |
| | 反思修复率 | 0 条结果时，反思循环能否生成正确 SQL | ❌ |
| **Coordinator** | 路由准确率 | 多类查询（SQL / FlyWire / 仿真 / 闲聊）的分类准确率 | ❌ |
| | 端到端正确率 | 用户问题 → 最终回答的准确性评估 | ❌ |
| | 自省改善率 | 首次不满意→重试后结果改善的比例 | ❌ |
| **SQL Executor** | 查询延迟 | 简单/复杂查询的 P50/P95/P99 延迟 | ✅（benchmark.py） |
| | 安全拦截率 | 非 SELECT 语句 100% 被拒绝 | ✅（verify_sql_executor） |
| **MemoryStore** | 检索相关性 | top-3 检索结果与查询语义的相关性（需要标注数据） | ❌ |
| **SimulationRunner** | 仿真成功率 | Brian2 代码成功执行的比例 | ❌ |
| | 输出捕获完整性 | stdout/stderr 无截断 | ❌ |

---

### 四、结论：哪些文件真正衡量项目好坏？

按"质量衡量价值"排序：

| 排序 | 文件 | 质量衡量价值 | 理由 |
|------|------|-------------|------|
| 🥇 | `tools/benchmark.py` | **高** | 提供了可量化的性能指标（延迟、吞吐、资源占用），能客观反映系统效率变化 |
| 🥈 | `verify_neuroscience_agent.py` | **中（有提升空间）** | 覆盖了核心 NL2SQL 链路，但缺少**正确性断言**，当前仅验证"能跑" |
| 🥉 | `verify_coordinator.py` | **中（有提升空间）** | 覆盖全链路路由，但缺少**路由准确性和自省效果**的断言 |
| 4 | `verify_sql_executor.py` | **中** | 安全拦截是质量属性，但维度单一 |
| 5 | `verify_memory_store.py` | **低** | 仅验证 CRUD 可用，不验证检索质量 |
| 6 | `verify_llm.py` | **低** | 仅验证方法签名存在 |
| 7 | `verify_imports.py` | **低** | 仅验证 import 不报错 |
| 8 | `verify_simulation_runner.py` | **低** | 仅验证 exec 框架可用 |

**核心结论**：当前验证套件中，**真正能衡量项目好坏的只有 `tools/benchmark.py`**（性能维度）。
其余脚本更多是**冒烟测试**——它们能告诉你"系统没炸"，但无法告诉你"系统好不好"。

---

### 五、改进建议

#### 5.1 快速升级现有脚本（低投入，高回报）

**升级 `verify_neuroscience_agent.py` → 真正的 NL2SQL 准确率评测**

```python
# 思路：准备一组 ground-truth 查询对
KNOWN_QUERIES = [
    ("connection 表有多少条记录？", 
     "SELECT COUNT(*) FROM connection", 
     "exact_match"),
    ("找出发射 GABA 的突触连接",
     "SELECT * FROM connection WHERE neuropil = 'GABA'",
     "fuzzy_match"),  # 列名可能是 neurotransmitter
    ("CA1 区域有多少个神经元",
     "SELECT COUNT(*) FROM neurons WHERE region = 'CA1'",
     "fuzzy_match"),
]

def run():
    agent = get_neuroscience_agent()
    score = 0
    for nl, expected_sql, match_type in KNOWN_QUERIES:
        res = agent.execute(nl, context={})
        if match_type == "exact_match":
            ok = normalize_sql(res["sql"]) == normalize_sql(expected_sql)
        else:
            ok = fuzzy_sql_match(res["sql"], expected_sql)
        score += ok
    print(f"NL2SQL 准确率: {score}/{len(KNOWN_QUERIES)}")
```

**升级 `verify_coordinator.py` → 路由准确率评测**

```python
KNOWN_INTENTS = [
    ("connection 表有多少条记录？", "nl2sql"),
    ("查询神经元 12345 的下游连接", "flywire_query"),
    ("运行 HH 模型仿真", "run_simulation"),
    ("你好，今天天气怎么样", "chat"),
]

def run():
    c = Coordinator()
    llm = get_llm_client()
    tools = get_tool_definitions()
    score = 0
    for query, expected_tool in KNOWN_INTENTS:
        intent = llm.detect_intent(query, tools)
        ok = intent["name"] == expected_tool
        score += ok
    print(f"路由准确率: {score}/{len(KNOWN_INTENTS)}")
```

#### 5.2 新增质量评测脚本（中投入，高回报）

建议新增以下脚本：

| 脚本 | 衡量指标 | 说明 |
|------|----------|------|
| `verify_nl2sql_accuracy.py` | NL2SQL 准确率（精确 + 模糊） | 20+ 条 ground-truth 查询对，评估 SQL 生成质量 |
| `verify_routing_accuracy.py` | 意图识别准确率 | 5 类共 25 条测试查询，验证 tool 选择是否正确 |
| `verify_reflection_effect.py` | 自省循环改善率 | 故意构造空结果查询，验证反思能否修正 |
| `verify_robustness.py` | 异常处理能力 | 空输入、特殊字符、超长文本、SQL 注入尝试等 |
| `verify_regression.py` | 回归检测 | 固定查询集，对比前后输出的 diff，防止功能退化 |

#### 5.3 质量评分卡（Quality Scorecard）

建议将上述指标汇总为一个 **质量评分卡**，每次运行输出统一的分数：

```
NeuroSystem 质量评分卡                       2026-06-19
═══════════════════════════════════════════════════════
 冒烟测试 ................ 5/5  ✅
 路由准确率 .............. 23/25 (92%) ✅
 NL2SQL 准确率 ........... 17/20 (85%) ⚠️
 反思改善率 .............. 3/5  (60%)  ⚠️
 SQL 安全拦截 .............5/5  (100%) ✅
 异常处理 ................ 8/10 (80%)  ✅
───────────────────────────────────────────────
 综合质量评分 ............ 82%          ✅
═══════════════════════════════════════════════════════
```

---

### 六、当前 `run_all.py` 的修改说明

你在 `run_all.py` 中新增的 `site` 模块处理和 `sys.path` 重排序逻辑：

```
# 作用：确保 Conda 环境下的 site-packages 优先级高于用户级
#      site-packages (%APPDATA%\Python)，避免版本冲突
# 触发条件：当同时安装了 Conda env 和用户全局 Python 包时，
#           caveclient 等依赖可能拉取不兼容的 requests/urllib3
# 副作用：不影响测试逻辑本身，属于运行环境修复
```

这是一个**运行环境层面的修复**，不影响验证脚本的功能逻辑，但能保证在混合 Python 环境中测试结果的可靠性。

---

## 七、总结

| 当前状态 | 建议目标 |
|----------|---------|
| 5 个冒烟测试 + 2 个集成测试 | 5 个冒烟测试 + 5 个质量评测 + 1 个质量评分卡 |
| 验证"能不能跑" | 验证"跑得好不好" |
| 通过/失败二元结果 | 百分比分数 + 趋势追踪 |
| 每次手动运行 | CI 自动运行 + 历史趋势图表 |
