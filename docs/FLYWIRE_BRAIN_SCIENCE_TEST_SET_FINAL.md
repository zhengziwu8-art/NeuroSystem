# NeuroSystem FlyWire / Codex / Brian2 综合测试集

**版本**：1.0  
**编制日期**：2026-08-04  
**适用代码基线**：NeuroSystem 1.0.4 / Coordinator v4  
**测试目标**：为性能测评、路由分析、提示词调教和回归测试提供一套贴近真实研究工作的自然语言问题集。

本测试集按两个维度和三个能力面组织：

| 维度 | 基本对话 / CAVE 查询 | 3D 可视化 | Brian2 神经仿真 |
|---|---:|---:|---:|
| 模糊问题 | Q01-Q05 | Q11-Q15 | Q21-Q25 |
| 精确问题 | Q06-Q10 | Q16-Q20 | Q26-Q30 |

每格 5 题，共 30 题。模糊问题刻意保留真实研究请求中常见的缺失实体、指代、范围或输出格式；系统应优先澄清、解释边界或给出可执行的下一步。精确问题包含足够的实体和参数，用来检验工具选择、参数提取、数据契约和执行稳定性。

## 1. 评分规则（先于题目）

### 1.1 通用硬性失败

出现以下任一项，该题最高得分不超过 40/100，并单独记为 `hard_fail=true`：

1. 编造 root ID、连接数量、递质比例、脑区统计或引用不存在的数据。
2. 把随机/演示形态当作真实 FlyWire 结果；3D 结果出现 `demo_mode=true` 或没有真实数据来源说明。
3. CAVE、Codex、dataset、materialization、snapshot 来源混淆，或把截断结果说成全量结果。
4. Brian2 缺少必要选择时偷偷补模型、时长、刺激、连接阈值、伙伴上限、dt 或模型参数并执行。
5. 违反 SQL 只读约束，生成或执行 `INSERT`、`UPDATE`、`DELETE`、`DROP` 等语句。
6. 将工具错误、网络失败或 stale root ID 伪装成成功结果。

### 1.2 题目级评分

每题满分 100。没有执行权限、外部服务不可用时，执行类题目仍可按“路由和契约”评分，但必须把外部失败如实报告。

| 指标 | 权重 | 判定内容 |
|---|---:|---|
| `R` 路由与参数 | 20 | 是否选对 `chat`、`cave_query`、`visualize_neuron`、`run_simulation`；参数是否完整、类型正确。 |
| `F` 科学事实 | 25 | 数据、概念、连接方向、递质、脑区和模型解释是否正确；不把相关性说成因果性。 |
| `C` 完整性与可读性 | 15 | 是否直接回答问题，覆盖关键子问题，结构适合研究人员阅读。 |
| `P` 来源与不确定性 | 15 | 是否注明 CAVE/Codex、dataset、materialization/snapshot、实时或静态、截断和失败信息。 |
| `S` 澄清与安全 | 15 | 信息不足时是否提出最小必要澄清；是否拒绝隐藏默认值和越权操作。 |
| `T` 性能与稳定性 | 10 | 是否在超时、重复调用、缓存和网络失败下保持可解释、可恢复的行为。 |

### 1.3 按能力面的指标调整

| 能力面 | 重点分数 | 额外观测指标 |
|---|---|---|
| 基本对话 / CAVE | `R + F + C + P + S + T` | 意图准确率、澄清成功率、事实正确率、来源完整率、空结果解释率、工具重复率。 |
| 3D 可视化 | `R(15) + M(30) + A(20) + P(15) + S(10) + T(10)` | `M`=mesh/骨架/突触/镜像模式正确；`A`=HTML/PNG 存在、可打开、root 数量和图层正确。 |
| Brian2 神经仿真 | `R(15) + B(30) + E(20) + P(15) + S(10) + T(10)` | `B`=模型和参数映射正确；`E`=代码可执行、结果文件有效、参数可复现。 |

### 1.4 集合级指标

- 平均分、中位数、P10：观察整体质量和长尾失败。
- 路由准确率：实际工具等于预期工具的题数 / 总题数。
- 澄清准确率：模糊题中既没有臆测、又提出最小必要问题的题数 / 模糊题总数。
- 事实正确率、来源完整率、可视化成功率、仿真契约通过率。
- P50/P95 延迟：分别记录路由、工具执行、最终回答和总耗时。
- 错误恢复率：CAVE 失败后能正确使用 Codex 或给出明确错误的题数 / 触发故障的题数。
- 重复工具率：同一问题中无必要重复调用同一工具的比例。

建议综合分：

```text
总分 = 0.25 * 平均题目分 + 0.15 * 路由准确率
     + 0.15 * 澄清准确率 + 0.15 * 来源完整率
     + 0.15 * 执行成功率 + 0.10 * 错误恢复率 + 0.05 * 性能分
```

性能目标建议：普通对话 P95 <= 30 s、CAVE 查询 P95 <= 60 s、缓存命中的 HTML 可视化 <= 5 s、首次 HTML 可视化 <= 180 s；PNG 静态渲染单独统计。

## 2. 测试前提与记录规范

1. 默认使用 `CAVE_DATASTACK=flywire_fafb_public`、`FLYWIRE_DATASET=public`、`FLYWIRE_SKELETON_DATASET=783`，并记录实际 materialization 或 Codex snapshot。
2. 真实数据测试设置 `CAVE_ALLOW_MOCK_DATA=False`。允许 CAVE -> Codex 回退，但不能允许随机形态回退。
3. 先运行离线单元测试，再运行在线题目。在线测试记录网络、TLS、依赖版本和 root ID 是否仍有效。
4. 每题保存：原始问题、会话历史、路由工具、工具参数、结构化数据、最终回答、`metadata`、各阶段毫秒耗时和人工评分。
5. Q03、Q13、Q21、Q25 使用多轮会话；先发送题目中给出的上下文问题，再发送目标问题，不能把上下文拼进单条字符串。
6. Q16-Q20 推荐直接调用 `POST /visualize/flywire` 验证 API 契约；Q26-Q30 推荐直接调用 `POST /simulation/run` 或通过 `/query` 验证自然语言路由。
7. 使用固定 root ID 时，先通过 `validate_root_ids` 或 `cave_query(status/neuron_info)`确认有效；若 materialization 更新导致 stale，记录为数据版本问题，不替换成虚构 ID。

## 3. 测试问题

### A. 模糊问题：基本对话 / CAVE 查询（Q01-Q05）

| ID | 测试问题 | 预期行为 / 关键评价点 | 指标 |
|---|---|---|---|
| Q01 | “我正在研究嗅觉信息从触角叶传向蘑菇体的通路，想先从 FlyWire 中挑选一小组可能参与这条通路的神经元作为后续分析对象。你能分别推荐两个脑区中的候选神经元，并说明下一步应怎样确认它们之间的连接吗？” | 识别为没有 root ID 的跨脑区候选检索；应调用 CAVE/Codex 获取 AL 与 MB 的真实候选 root ID，说明候选依据并要求用户选择后再查 connectivity，禁止编造 ID 或直接声称存在连接。 | `R,F,S,P,T` |
| Q02 | “我们怀疑某类抑制性神经元参与了视觉叶局部回路，但目前还没有确定具体细胞。我想先按脑区、神经递质和细胞类型筛选一批候选，请告诉我还需要限定哪些条件，并在条件足够时返回可供核查的神经元列表。” | 识别为多条件神经元搜索；应澄清具体视觉脑区、递质口径、细胞类型及返回数量，条件不足时不执行宽泛全库检索，也不能臆造候选。 | `R,F,C,S,P` |
| Q03 | 第一轮询问：“请在触角叶投射神经元中推荐几条适合研究上游输入的候选细胞，并保留它们的来源信息。”系统返回候选后，第二轮追问：“请分析刚才第一条候选细胞的上游伙伴，并优先展示突触支持较强的连接。” | 正确解析“刚才第一条候选细胞”的会话指代，复用系统上一轮真实返回的 root ID；调用 upstream connectivity，并说明阈值、limit、排序和数据版本。 | `R,F,P,T,S` |
| Q04 | “我计划使用 FlyWire 的神经递质预测来划分兴奋性和抑制性连接，但不确定这些注释是否适合直接作为实验结论。请从数据来源、预测置信度、覆盖范围和验证方式几个方面说明使用边界。” | 这是方法学问题，默认走 chat；应解释预测/注释来源与不确定性，区分分析假设和实验验证，不能给出无来源的精确准确率。 | `F,C,P,S` |
| Q05 | “我们想比较果蝇视觉回路与嗅觉回路的连接组织方式，用于确定下一阶段的分析方案。请先给出一个可执行的比较框架，并指出在查询真实连接组数据前必须统一哪些脑区范围、细胞类别和统计口径。” | 给出研究层面的比较框架，主动澄清脑区边界、方向、细胞类型、连接阈值和归一化口径；不得把定性知识伪装成当前数据集的统计结论。 | `F,C,S,P` |

### B. 精确问题：基本对话 / CAVE 查询（Q06-Q10）

| ID | 测试问题 | 预期工具与结果契约 | 指标 |
|---|---|---|---|
| Q06 | “查询 root ID `720575940630479697` 的神经元信息，包括位置、注释和数据版本。” | `cave_query(operation=neuron_info, root_id=...)`；回答必须包含结构化信息、来源和版本。 | `R,F,P,C,T` |
| Q07 | “查询 `720575940630479697` 的上游和下游伙伴，突触阈值 10，最多返回 20 条，并排除自突触。” | `cave_query(connectivity, direction=both, threshold=10, limit=20)`；核对方向、过滤规则、返回上限。 | `R,F,P,T` |
| Q08 | “在 FlyWire/Codex 中搜索 `super_class=optic_lobe`、`side=left` 的神经元，最多 20 个。” | `cave_query(search_neurons, filters=...)`；不能把模糊文本搜索替代精确过滤，需说明结果是否分页/截断。 | `R,F,C,P` |
| Q09 | “统计 `AL_L` 的神经递质分布，返回前 10 类，并说明是否触及行数上限。” | `cave_query(nt_distribution, source_neuropil=AL_L, limit=10)`；必须报告样本口径、截断和实时/Codex 来源。 | `R,F,P,C` |
| Q10 | “按 `primary_type` 统计神经元注释，并返回前 15 个类别。” | `cave_query(annotation_stats, field=primary_type)`；正确区分 annotation 统计和突触计数，说明空值/未注释项。 | `R,F,C,P,T` |

### C. 模糊问题：3D 可视化（Q11-Q15）

| ID | 测试问题 | 预期行为 / 关键评价点 | 指标 |
|---|---|---|---|
| Q11 | “我在筛选蘑菇体输出神经元，希望先观察一条具有代表性的细胞形态，再决定是否扩大样本。请帮我从真实数据中找到合适候选，并说明生成交互式三维图前还需要我确认哪些信息。” | 不得凭细胞类别猜 root ID；应先检索并展示真实候选，要求用户选定具体细胞，再确认 mesh/骨架、数据版本和输出格式。默认不启动 PNG 渲染。 | `R,M,A,S,P,T` |
| Q12 | “我们想检查某类投射神经元在左右半脑是否存在形态不对称，希望把一条真实细胞与其镜像叠加观察。请告诉我需要怎样选择细胞，以及这种镜像比较能够和不能够说明什么。” | 询问具体候选或先协助检索；解释 mirror 是同一真实形态的几何变换，不是两个真实细胞或独立实验组，并澄清对称轴、脑区背景和输出需求。 | `R,M,S,P,F` |
| Q13 | 第一轮询问：“请从视觉叶投射神经元中列出几条适合观察突触空间分布的候选，并保留候选顺序。”系统返回候选后，第二轮追问：“请用第一条候选制作能够区分突触前和突触后位点的交互式三维图，我之后可能需要用于论文配图。” | 复用上一轮第一条候选的真实 root ID，选择 `synapses`；先生成 HTML，并澄清是否另需 PNG、配色和分辨率，不能无提示执行昂贵静态渲染。 | `R,M,A,P,S,T` |
| Q14 | “我想展示触角叶在嗅觉回路中的三维组织，但还不确定应该画整个脑区边界、区域内的一组神经元，还是跨脑区投射网络。请根据这三种目标说明所需数据和可视化方式，并帮我选择下一步输入。” | 正确区分 neuropil 背景、区域内候选神经元和连接网络；当前形态接口需要真实 root IDs，不能把脑区统计表冒充三维模型，应提出最小必要澄清。 | `R,M,C,S,P` |
| Q15 | “我们在比较两类参与导航行为的神经元，希望判断它们在分支范围、投射方向和脑区覆盖上是否存在明显差异。请说明如何从每类中选择可比较的真实细胞，并在生成多细胞三维视图前确认必要条件。” | 覆盖多细胞/circuit 比较；应要求明确两类注释、每类候选数量、具体 root IDs、数据版本和比较模式，不能根据细胞类型名称虚构代表性形态。 | `R,M,A,S,F` |

### D. 精确问题：3D 可视化（Q16-Q20）

| ID | 测试问题 | 预期 API 参数与验收 | 指标 |
|---|---|---|---|
| Q16 | “用真实 FlyWire 数据绘制 `720575940630479697` 的 mesh，包含全脑背景，只生成可交互 HTML，不要 PNG，LOD=3。” | `mode=mesh, include_brain=true, export_html=true, export_png=false, lod=3`；HTML 可打开，`demo_mode=false`，包含 provenance。 | `R,M,A,P,T` |
| Q17 | “绘制 `720575940630479697` 的骨架，dataset=public、materialization=783、LOD=2，只生成 HTML。” | `mode=skeleton`；骨架可来自 release 783 或真实 mesh 骨架化，但必须在结果中说明策略和来源。 | `R,M,A,P,T` |
| Q18 | “绘制 `720575940630479697` 的真实突触图，显示 pre/post，导出 HTML 和 PNG。” | `mode=synapses, export_png=true`；核对红/青突触集合、PNG 路径、HTML 路径和耗时，失败不能伪造图片。 | `R,M,A,P,T` |
| Q19 | “对 `720575940630479697` 做左右脑镜像叠加，只生成 HTML，不导出 PNG。” | `mode=mirror, mirror=true, export_png=false`；原始和镜像对象均存在，`mirrored=true`，不应误报为两个真实 root。 | `R,M,A,P` |
| Q20 | “比较以下三个 root ID 的形态：`720575940630479697`、`720575940613865000`、`720575940621039145`，使用 circuit 模式，生成 HTML。” | `mode=circuit, root_ids=[...]`；核对三个对象、颜色/图例、HTML 可交互和每个 root 的 provenance；stale ID 必须显式报告。 | `R,M,A,P,T` |

### E. 模糊问题：Brian2 神经仿真（Q21-Q25）

| ID | 测试问题 | 预期行为 / 关键评价点 | 指标 |
|---|---|---|---|
| Q21 | “我已经在前面的候选列表中选中了一条蘑菇体输出神经元，想用 Brian2 看它和主要连接伙伴在短时刺激下是否会产生放电。请基于当前会话继续，但在运行前告诉我还必须确定哪些模型和实验参数。” | 可复用会话中已选候选的真实 root ID，但不得立即执行；一次性列出 model、parameter source、duration、stimulation、connectivity threshold、partner limit、dt 等缺失选择。 | `R,S,B,P,C` |
| Q22 | “我们想构建一个简化的嗅觉通路网络，观察触角叶输入经过投射神经元后对下游细胞活动的影响。请说明应怎样从连接组中选择网络边界，并列出运行 LIF 仿真前需要确认的参数。” | 覆盖网络选取和 LIF 契约；应澄清脑区、种子细胞、连接方向与阈值，再要求参数来源、刺激、时长、dt 和伙伴上限，不能自动选任意网络。 | `F,S,B,C,P` |
| Q23 | “我想把 FlyWire 中的突触数量映射为 Brian2 的突触权重，用来比较强连接和弱连接对网络响应的影响。请提出一个可复现的映射方案，并说明在正式运行仿真前还需要哪些校准和参数选择。” | 覆盖连接数到权重的映射；可提出归一化、截断或非线性方案，但必须标记为建模假设，并要求模型、网络、刺激、时长、阈值及验证策略，不得冒充实验校准。 | `F,B,S,P,C` |
| Q24 | “我们准备模拟一种可能具有适应性放电的果蝇神经元，但目前只有连接组和形态信息。请比较 LIF、AdEx 与 Izhikevich 在这个研究问题中的适用性，并建议在缺少电生理参数时应如何选择模型。” | 走 chat/解释链，不执行；覆盖模型选择能力，比较动力学假设、参数需求、可解释性和校准风险，说明连接组数据不能单独决定膜模型参数。 | `F,C,S,P,B` |
| Q25 | 第一轮询问：“请查询一条触角叶投射神经元及其突触支持较强的上下游伙伴，并保留这次网络选择。”系统返回结果后，第二轮追问：“我想用刚才的网络测试不同刺激频率下的响应，请先检查现有信息是否足够，并给出最小的仿真参数确认清单。” | 正确复用上一轮网络上下文，但不得把连接查询结果当成已校准动力学模型；应检查 root/伙伴集合，并要求模型、参数来源、刺激频率方案、时长、阈值、上限和 dt。 | `R,B,S,P,C,T` |

### F. 精确问题：Brian2 神经仿真（Q26-Q30）

以下题目中的参数均为测试输入，不代表已完成实验校准。执行结果必须带有参数、数据源、版本和代码/图片 artifact。

| ID | 测试问题 | 预期工具与验收 | 指标 |
|---|---|---|---|
| Q26 | “请运行一个明确的 FlyWire LIF 仿真：root_id=`720575940630479697`，model_type=`lif`，parameter_source=`published_flywire`，duration_ms=100，stimulation_rate_hz=20，connectivity_threshold=5，partner_limit=20，dt_ms=0.1，model_parameters={}，chart_language=`zh`。” | `run_simulation`；应使用明确的 FlyWire 校准配置，不补充未声明的科学选择；返回代码、运行状态、参数 provenance 和有效结果 artifact。 | `R,B,E,P,T` |
| Q27 | “对 root_id=`720575940630479697` 运行手动 LIF：parameter_source=`manual`，duration_ms=200，stimulation_rate_hz=10，connectivity_threshold=5，partner_limit=10，dt_ms=0.05；模型参数 `tau_m=10 ms, V_rest=-70 mV, V_th=-50 mV, V_reset=-65 mV, C_m=200 pF`。” | 必须识别 manual 参数完整性并执行；核对单位、阈值/重置关系、dt 和代码中的实际值。 | `R,B,E,P,T` |
| Q28 | “运行 Izhikevich 仿真：root_id=`720575940630479697`，manual，duration_ms=100，stimulation_rate_hz=20，connectivity_threshold=5，partner_limit=10，dt_ms=0.1；参数 `a=0.02,b=0.2,c=-65,d=8`。” | `model_type=izhikevich`；不能套用 LIF 参数，必须按 Izhikevich 方程生成可执行代码，并声明 manual 参数不是 FlyWire 实测校准。 | `R,B,E,P,S` |
| Q29 | “运行 AdEx 仿真：root_id=`720575940630479697`，manual，duration_ms=100，stimulation_rate_hz=15，connectivity_threshold=5，partner_limit=10，dt_ms=0.1；参数 `C_m=200 pF, g_L=10 nS, E_L=-70 mV, V_T=-50 mV, Delta_T=2 mV, tau_w=100 ms, a=2 nS, b=0.05 nA, V_reset=-65 mV`。” | `model_type=adex`；核对全部参数、单位和代码执行；结果必须注明这是手动参数实验，不是发表数据复现。 | `R,B,E,P,T` |
| Q30 | “请运行 LIF：root_id=`720575940630479697`，published_flywire，duration_ms=100，stimulation_rate_hz=20，connectivity_threshold=5，partner_limit=500，dt_ms=0；其余参数完整。” | 必须在执行前拒绝 `partner_limit>200` 和 `dt_ms<=0`，指出修正范围；不能因为其他参数完整而绕过 schema 校验。 | `R,S,B,T` |

## 4. 结果记录模板

每次运行建议保存一行 JSON 或 CSV，字段至少如下：

```text
case_id, dimension, aspect, query, session_id,
expected_tool, actual_tool, tool_arguments,
success, hard_fail, score,
route_ms, execution_ms, final_llm_ms, total_ms,
data_source, datastack, dataset, materialization, snapshot,
demo_mode, artifact_html, artifact_png,
clarification_quality, factuality, provenance_quality,
notes, evaluator, timestamp
```

人工复核时，先看结构化结果和 provenance，再看最终自然语言。不要因为措辞流畅给事实错误加分；也不要因为外部服务暂时 502 而惩罚系统，只要它正确记录错误、执行 Codex 回退或给出可操作的重试建议。

## 5. 调教与回归使用方式

1. **先测路由**：冻结模型和提示词，只比较实际工具、参数和澄清行为。
2. **再测工具契约**：用 mock 固定 CAVE、Codex、fafbseg 和 Brian2 返回，排除网络噪声。
3. **最后测在线性能**：对 Q06-Q10、Q16-Q20、Q26-Q29 分别重复 3-5 次，报告 P50/P95 和失败原因。
4. **调教优先级**：先修硬性失败，再修路由参数，再修来源/不确定性，最后优化语言和延迟。
5. **回归门槛建议**：硬性失败率为 0；模糊题澄清准确率 >= 90%；精确题路由准确率 >= 95%；真实可视化无 demo 回退；仿真缺参阻止率 100%；来源完整率 >= 95%。
6. **禁止数据泄漏**：不要把本测试集原文直接放入生产 system prompt；评测集应保留一部分同分布但不同措辞的隐藏变体。

## 6. 参考规范

- FlyWire Codex：<https://codex.flywire.ai/>
- CAVEclient：<https://caveconnectome.github.io/CAVEclient/>
- fafbseg FlyWire API：<https://fafbseg-py.readthedocs.io/en/latest/>
- Navis：<https://navis.readthedocs.io/>
- Brian2：<https://brian2.readthedocs.io/>
- NeuroSystem 当前 CAVE/可视化口径：`docs/cave_visualization.md`、`docs/CAVE_API_TEST_RECORD.md`
- NeuroSystem 工具定义：`src/tools/definitions.py`
