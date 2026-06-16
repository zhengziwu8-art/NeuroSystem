# NeuroSystem 任务规则

> 本文件中的规则会在系统启动时自动导入 Chroma 向量数据库，
> 各 Agent 在执行时通过 `RuleStore.retrieve(tool_name)` 动态检索并注入 system prompt。

---

## nl2sql

### 脑区匹配规则
- `names.group` 字段匹配脑区必须使用 `LIKE` 前缀匹配，**禁止**使用精确等号 `=`。
  正确示例：`WHERE n.group LIKE 'AL%'`
  错误示例：`WHERE n.group = 'AL'`

### 递质筛选规则
- 神经递质类型存储在 `neurons.nt_type` 字段，**不要**使用 `connection.nt_type`。
  正确示例：`JOIN neurons n ON c.pre_root_id = n.root_id WHERE n.nt_type = 'GABA'`
- 可用递质值：`GABA`、`ACH`、`GLUT`、`SER`、`OCT`、`DOP`、`TAUR`、`TYR`、`HIS`、`ALLAT`、`BURS`、`CCAP`、`CRZL`、`DH`、`EH`、`ETH`、`FMRF`、`ILP`、`MIP`、`MS`、`NPF`、`OK`、`PK`、`PROC`、`PTTH`、`PYRO`、`RPSP`、`SIF`、`SP`、`TK`、`TRISSIN`。

### 连接查询规则
- 默认的 `connection` 表 JOIN `neurons` 时，使用 `c.pre_root_id = n.root_id` 获取递质信息。
- 如需获取神经元名称，JOIN `names` 表：`JOIN names n2 ON c.pre_root_id = n2.root_id`。
- 查询突触数量时使用 `connection.syn_count` 字段。
- 查询连接记录时限制最多返回 50 行，除非用户明确要求更多。

### 输出格式规则
- 只输出 SQL 语句本身，不加额外解释。
- 如果用户要求解释，则分两段输出：先 SQL（代码块），再文字说明。
- SQL 关键字使用大写（SELECT、FROM、WHERE、JOIN 等）。

### 表结构参考
- `connection` 表：`id`, `pre_root_id`, `post_root_id`, `neuropil`, `syn_count`, `nt_type`
- `neurons` 表：`root_id`, `nt_type`, `hemibrain_type`, `side`, `soma_xyz`, `soma_neuropil`
- `names` 表：`root_id`, `name`, `group`, `type`, `cns_name`
- `classification` 表：`root_id`, `superclass`, `class`, `subclass`, `superfamily`, `family`

---

## flywire_query

### 下游查询
- 查询下游神经元时默认限制返回 100 条。
- 如果用户未提供神经元 ID，要求用户提供 15 位以上的 root ID。
- 返回结果应包含：伙伴 ID、突触数量、递质类型（如有）。

### 上游查询
- 查询上游神经元时默认限制返回 100 条。
- 规则同上游查询。

### Neuroglancer 链接
- 生成 Neuroglancer URL 时，使用 `flywire_service.get_neuroglancer_url(neuron_id)` 方法。
- 返回纯 URL 即可，不需要额外说明。

### 通用规则
- 神经元 root ID 是 15 位以上的数字。
- 如果查询失败（403/超时），返回友好提示："FlyWire 数据服务暂时不可用，请稍后重试。"

---

## run_simulation

### 仿真规则
- 仿真前必须获取神经元的下游连接数据。
- 使用 `code_generator.generate_from_circuit_data()` 生成代码。
- 仿真时长默认 100ms，步长 0.1ms。
- 如果仿真执行失败，返回代码和错误信息，不要丢弃生成的代码。

---

## analyze_architecture

### 分析范围
- 分析范围只包括 `src/` 目录下的 `.py` 文件。
- 排除 `__pycache__`、`.venv`、`.git` 等无关目录。
- 文件超过 300 行标记为过长文件。
- 报告应包含：模块列表、类清单、函数清单、依赖图、循环依赖检测。

---

## chat

### 回答规则
- 优先使用检索到的项目代码上下文回答问题。
- 如果用户询问项目功能，结合 `docs/` 目录下的文档回答。
- 如果不知道答案，明确说"根据当前上下文无法确定"，不要编造。
- 回答使用中文，专业术语可保留英文（如 "Long-Term Potentiation (LTP)"）。
