# NeuroSystem 项目进阶路线与学习建议

> 你现在的感受（"盲人走路"、"AI 答案不理想"、"SQL 不适配数据库"）
> 是这个方向几乎所有开发者都会遇到的瓶颈。这不是你个人的问题，
> 而是 **NL2SQL + AI Agent** 这个领域本身的固有挑战。
> 本文档帮你把"黑箱"拆解成可逐个击破的模块。

---

## 一、核心瓶颈诊断

先对你遇到的问题做归因分析：

### 问题 1：「AI 给出的 SQL 不适配数据库」

```
你： "connection 表有多少条记录？"
AI：  SELECT COUNT(*) FROM connection WHERE neuropil = 'GABA'
                                     ^^^^^^^^^^^^^^^^^^^^^^^^^^
                                     问题：WHERE 条件是你没要求的
```

**根本原因链：**

```
LLM 训练数据中的" neuroscience "知识 ≠ 你的 MySQL 表结构
        ↓
LLM 生成 SQL 时"过度发挥"，加了它以为存在但实际不存在的列/值
        ↓
SQL 执行报错 或 返回 0 条（列名写错）或 返回错误结果（条件多余）
```

**这不是模型不够强**，而是 **Prompt 工程 + Schema 表达 + 约束方法** 三个方面需要系统优化。

### 问题 2：「AI 答案不理想」

```
你： "分析一下这个项目的问题"
AI： 给出了一段泛泛而谈的通用建议
```

**原因：**
- LLM 没有足够的高质量上下文（代码结构、运行日志、数据库内容）
- Agent 的 "记忆" 只是 Chroma 相似度检索，没有 **结构化推理**
- 没有让 LLM 先收集信息再下结论（ReAct / Chain-of-Thought 缺失）

---

## 二、学习路线（按优先级排列）

### 🥇 第一阶段：先让你的 NL2SQL 从"不可用"到"可用"

这是你目前最痛的点，优先攻克。

#### 📚 必学资源

| 资源 | 为什么学 | 时长 |
|------|---------|------|
| **OpenAI Prompt Engineering Guide** | NL2SQL 的 Prompt 设计是所有技巧的基础 | 2 小时 |
| [docs.anthropic.com/claude/docs/prompt-engineering](https://docs.anthropic.com/claude/docs/prompt-engineering) | | |
| **DAIL-SQL 论文** (arXiv:2406.05305) | 当前 NL2SQL 最先进的 Prompt 策略（Few-shot + 选择性标注） | 4 小时 |
| **Text-to-SQL 的 Few-shot 最佳实践** | 学会给 LLM 提供"相似问题-正确 SQL"对，而非全部 schema | 3 小时 |
| [github.com/ShawDa/Text2SQL-Survey](https://github.com/ShawDa/Text2SQL-Survey) | Text-to-SQL 综述，包含方法分类和 Benchmark | 通读即可 |

#### 🔧 具体改进方向（可以直接动手）

1. **Schema 精简**（最高性价比）
   - 不要一股脑把所有表的所有列都塞进 Prompt
   - 先用 LLM 判断问题涉及哪些表，只给这些表的 schema
   - 效果：❌ 10 张表 × 20 列 = 200 列 → ✅ 2 张表 × 5 列 = 10 列，准确率显著提升

2. **Few-shot 示例**（第二高性价比）
   - 针对你的数据库，人工编写 5-8 条"问题 → SQL"示例
   - 把这些示例放在 System Prompt 中
   - LLM 会模仿示例的写法，而不是自己"创造" SQL

3. **Grammar Constraint / SQL 校验**
   - 在 LLM 生成 SQL 后，用 sqlparse 解析验证
   - 检查列名/表名是否真实存在于你的数据库中
   - 如果出现不存在的列，立即返回错误并让 LLM 重试

---

### 🥈 第二阶段：从"能用"到"好用"——评估驱动改进

#### 📚 必学资源

| 资源 | 为什么学 | 时长 |
|------|---------|------|
| **Spider / Bird benchmark 论文** | NL2SQL 领域的标准评测集，了解评估方法 | 3 小时 |
| [yale-lily.github.io/spider](https://yale-lily.github.io/spider) | | |
| **LLM-as-Judge 评估方法** | 用 LLM 评价 LLM 的输出质量，自动化评估 | 2 小时 |
| [arxiv.org/abs/2306.05685](https://arxiv.org/abs/2306.05685) | | |

#### 🔧 具体改进方向

1. **构建你自己的评估集**（最重要）
   - 花一天时间写 20-30 条"**自然语言 → 正确 SQL → 预期结果**"
   - 这是你项目的"测试集"，没有它你永远在盲人摸象
   - 每次修改 Prompt 后跑一遍，看准确率变化

2. **Execution Accuracy（执行准确率）**
   - 不只比较 SQL 文本是否匹配，而是比较执行结果
   - 例：`SELECT COUNT(*) FROM connection` → 期望结果 15234 条
   - 能容忍 SQL 写法不同，只要结果相同就算对

3. **自动回归检测**
   - 把你的评估集做成 CI 的一部分
   - 修改代码后自动运行，防止"修了一个 bug 引出三个新 bug"

---

### 🥉 第三阶段：从"好用的工具"到"真正的智能 Agent"

#### 📚 必学资源

| 资源 | 为什么学 | 时长 |
|------|---------|------|
| **ReAct 模式论文** (arXiv:2210.03629) | Agent 思考-行动-观察循环的理论基础 | 3 小时 |
| **Anthropic 的 Tool Use 最佳实践** | Function Calling 的高级用法，并行调用、嵌套工具 | 2 小时 |
| [docs.anthropic.com/claude/docs/tool-use](https://docs.anthropic.com/claude/docs/tool-use) | | |
| **LangGraph / AutoGen** | 多 Agent 编排框架，比你的手动 Coordinator 更健壮 | 8 小时 |
| [langchain-ai.github.io/langgraph](https://langchain-ai.github.io/langgraph/) | | |

#### 🔧 具体改进方向

1. **ReAct 循环代替单轮生成**
   - 当前流程：用户问 → LLM 生成 SQL → 执行 → 返回
   - 改进后：用户问 → LLM 思考 → 决定查哪些表 → 查 schema → 生成 SQL → 执行 → 观察结果 → 判断是否满意 → 重试或解释

2. **Multi-step reasoning**
   - 复杂问题拆解为多个简单步骤
   - 例："找到 GABA 神经元的下游连接" → 先查 GABA 神经元 ID → 再查下游连接
   - 每一步之间传递中间结果

3. **Self-consistency / Majority voting**
   - 同一个问题问 LLM 3 次，取多数结果
   - 对 NL2SQL 能提升 5-10% 准确率

---

### 🏆 第四阶段：从"个人项目"到"有竞争力的系统"

#### 📚 必学资源

| 资源 | 为什么学 | 时长 |
|------|---------|------|
| **NeurIPS / ICML 相关论文** | 学术界最新进展，Follow SQL 生成的前沿 | 持续 |
| **Spider 排行榜** [yale-lily.github.io/spider-leaderboard](https://yale-lily.github.io/spider-leaderboard) | 看看顶尖系统的准确率（目前 GPT-4 约 85%，人类约 92%） | 参考 |
| **BIRD 排行榜** [bird-bench.github.io](https://bird-bench.github.io) | 更贴近真实场景的 Benchmark（脏数据、大数据库） | 参考 |

#### 🔧 具体改进方向

1. **Fine-tune 一个专用模型**
   - 用你的数据库 schema + 人工标注的查询对，微调一个小模型（如 DeepSeek-Coder-6.7B）
   - 效果通常比 GPT-4 zero-shot 好 10-20%
   - 工具：LLaMA-Factory, axolotl

2. **Database Feedback 增强**
   - 执行 SQL 后，把实际结果（列名、行数、样例数据）反馈给 LLM
   - LLM 可以根据真实数据分布修正自己的 SQL

3. **Ensemble 方法**
   - 同时用多个模型/多个 Prompt 生成 SQL
   - 用投票或 LLM 选择最佳结果

---

## 三、推荐学习平台汇总

### 中文平台（优先推荐，上手快）

| 平台 | 推荐内容 | 针对性 |
|------|---------|--------|
| **知乎 / 即刻** | 搜索 "NL2SQL 实践" "Text-to-SQL 落地" | 中文社区踩坑经验最多的地方 |
| **GitHub** | [sql-machine-learning/sqlflow](https://github.com/sql-machine-learning/sqlflow) | Text-to-SQL 工程化实现 |
| | [xlang-ai/Spider2](https://github.com/xlang-ai/Spider2) | Spider 基准测试工具集 |
| | [HiTZ/Text2SQL-Bench](https://github.com/HiTZ/Text2SQL-Bench) | 各种方法的评测对比 |
| **B站** | 搜索 "Prompt Engineering" "AI Agent 教程" | 视频教程，适合快速入门 |

### 英文平台

| 平台 | 推荐内容 | 针对性 |
|------|---------|--------|
| **arXiv** | 搜索 "NL2SQL" "Text-to-SQL" "LLM Agent" | 最新论文，了解前沿进展 |
| **Hugging Face** | Leaderboards / Datasets / Models | Spider, BIRD, WikiSQL 数据集 |
| **LangChain 官方教程** | [python.langchain.com](https://python.langchain.com) | Agent / Tool / Memory 实现参考 |
| **YouTube** | "Andrew Ng - AI Agentic Design Patterns" | 免费的 Agent 设计模式课程 |
| **DeepLearning.AI** | [deeplearning.ai](https://www.deeplearning.ai) | 付费但质量极高的 AI 课程（有 Agent 专项） |

### 社区

| 社区 | 价值 |
|------|------|
| **GitHub Discussions** (你的项目) | 把项目开源，吸引同领域的人参与 |
| **Hugging Face Discord** | 活跃的 ML 社区，NL2SQL 有专门频道 |
| **Reddit r/LocalLLaMA** | LLM 部署和应用讨论 |
| **知乎 NL2SQL 话题** | 中文 NLP 从业者的经验分享 |

---

## 四、针对你项目的具体行动清单（按优先级排序）

### 本周可以做的（低投入高回报）

- [ ] **1. 手工创建 10 条 "问题 → SQL" 示例**
  - 例如：`"connection 表有多少条记录" → "SELECT COUNT(*) FROM connection"`
  - 覆盖你数据库中最常用的 4 张表
  - 放入 `src/llm/prompts.py` 的 `get_sql_system_prompt()` 中

- [ ] **2. 精简 Prompt 中的 Schema**
  - 当前 `get_db_schema()` 返回所有表的全部列
  - 改为：先让 LLM 判断涉及哪些表，只给这些表的 schema
  - 或：固定给 `connection`, `neurons`, `names`, `classification` 四张表的核心列

- [ ] **3. 增加 SQL 执行后校验**
  - 在 `NeuroscienceAgent._process_nl_to_sql()` 中，执行 SQL 前先解析列名
  - 用 `DESCRIBE table` 结果验证列名是否存在
  - 不存在的列→反馈 LLM 重写

### 下个月可以做的

- [ ] **4. 构建 30 条评估集**（最关键）
  - 每条包含：自然语言 + 正确 SQL + 预期结果
  - 每次修改 Prompt 后运行评估，看分数变化

- [ ] **5. 实现 ReAct 推理**
  - 把当前 "LLM → SQL → 执行" 的单步改为 Think → Act → Observe 循环
  - 参考 LangGraph 的 ReAct Agent 实现

- [ ] **6. 引入 Few-shot 动态检索**
  - 对用户的每个问题，从示例库中检索最相似的 3 条示例
  - 仅将相似示例塞入 Prompt，而非所有示例

### 长期可以考虑的

- [ ] **7. 微调一个专用模型**
  - 用你的数据库 Schema + 你标注的 500+ 查询对
  - 微调 DeepSeek-Coder / Qwen-Coder
  - 工具：LLaMA-Factory（1 张 24GB 显卡即可）

- [ ] **8. 开源项目 + 建立用户反馈循环**
  - 让真实的神经科学研究者使用
  - 收集他们发现的问题，持续改进

---

## 五、一些心态建议

### 1. 先接受 LLM 会犯错

2026 年的 LLM 在 NL2SQL 上（即使是最好的模型）准确率也只有 85-90%。
这意味着 **每 10 条查询就有 1-2 条是错的**。
这不是你 Prompt 写得不好，而是这个领域本身的现状。

### 2. 不要追求 100% 准确率，而是追求 "可预见的失败模式"

- ❌ 目标：SQL 永远正确 → 不现实
- ✅ 目标：SQL 错误时，系统能自己发现并纠正 → 现实

你的**自省循环**（反思 + 诊断 SQL）就是这个方向，把它做扎实。

### 3. 用"构建 → 测量 → 学习"循环替代盲人摸象

```
构建 → 测量 → 学习 → 构建 → 测量 → 学习 ...
 ↓        ↓        ↓
 改Prompt  跑30条   哪些模式还在错？
 改Schema  评估集   为什么？
 加示例    看分数   怎么改？
```

**没有评估集，你就是在黑暗中走路。** 这是最核心的一条建议。

### 4. 你的项目本身已经远超平均水平

从一个需求出发，做到了：
- ✅ 完整的 Agent 架构（Coordinator → 多 Agent）
- ✅ Function Calling 路由
- ✅ ChromaDB 记忆系统
- ✅ 自省/反思循环
- ✅ 评估工具（benchmark.py）
- ✅ 模块化验证套件

你现在需要的不是"更多功能"，而是 **让已有功能更可靠**。
这恰恰是从"业余项目"迈向"专业系统"的必经之路。

---

## 参考资源链接汇总

| 链接 | 说明 |
|------|------|
| https://github.com/yale-lily/spider | NL2SQL 标准数据集 |
| https://github.com/ShawDa/Text2SQL-Survey | Text-to-SQL 综述 |
| https://github.com/HiTZ/Text2SQL-Bench | Text2SQL 评测框架 |
| https://python.langchain.com/docs/tutorials/agents/ | LangChain Agent 教程 |
| https://langchain-ai.github.io/langgraph/tutorials/ | LangGraph 多 Agent 教程 |
| https://github.com/hiyouga/LLaMA-Factory | 大模型微调工具 |
| https://github.com/OpenBMB/AgentVerse | 多 Agent 框架 |
| https://arxiv.org/abs/2210.03629 | ReAct 论文 |
| https://arxiv.org/abs/2406.05305 | DAIL-SQL 论文 |
| https://arxiv.org/abs/2306.05685 | LLM-as-Judge |
