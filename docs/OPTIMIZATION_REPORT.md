# NeuroSystem A+B 优化实施与演示汇报

> 汇报日期：2026-07-26
> 代码基线：`7762d23`（1.0.1）
> 已实施：A（CAVE/fafbseg 数据链路）+ B（3D 可视化与整体强化）
> 暂缓：C（认证、CORS 收紧及仓库历史产物治理）

## 1. 执行摘要

本轮把 FlyWire 查询和 3D 可视化重构为以真实公开数据为唯一事实来源的完整链路：

```text
FlyWire root ID
  -> CAVEclient：连接、核坐标、注释、脑区、递质、物化版本
  -> fafbseg.flywire：mesh、骨架、突触、neuropil、Neuroglancer URL
  -> Navis/flybrains：镜像、全脑模板、静态绘图
  -> Plotly：可交互 HTML
  -> FastAPI / Streamlit / CLI：访问、展示和下载
```

主要成果：

- 删除随机神经元、随机骨架和随机突触回退；失败时返回明确错误。
- 3D 部分按 [fafbseg FlyWire mirror 教程](https://fafbseg-py.readthedocs.io/en/latest/source/tutorials/flywire_mirror.html)重构。
- 支持 mesh、skeleton、synapses、mirror、circuit，以及全脑/neuropil 背景。
- 同时输出独立 Plotly HTML 和高清 PNG。
- API、Streamlit、CLI、Agent 全部接入统一可视化管线。
- 结果携带 dataset、datastack、materialization、root ID、LOD 和数据来源。
- 建立离线单元测试、真实 CAVE 在线测试、导入检查和依赖检查。

其他参考：[FlyWire neurons](https://fafbseg-py.readthedocs.io/en/latest/source/tutorials/flywire_neurons.html)、[FlyWire connectivity](https://fafbseg-py.readthedocs.io/en/latest/source/tutorials/flywire_connectivity.html)、[Navis](https://navis-org.github.io/navis/)。

## 2. 所有优化内容

### 2.1 依赖与环境

- Python 版本明确为 `>=3.12,<3.14`。
- 增加并验证 `caveclient`、`fafbseg`、`navis`、`flybrains`、`pytest`、`pytest-mock`。
- 清理重复的 ChromaDB 和 Sentence Transformers 依赖声明。
- 增加 pytest `live` marker，区分离线测试和真实网络测试。
- 已在 Python 3.12.8 项目 `.venv` 中验证完整依赖。

文件：`requirements.txt`、`pyproject.toml`、`.env.example`。

### 2.2 配置强化

| 配置项                            |                       默认值 | 用途                                     |
| --------------------------------- | ---------------------------: | ---------------------------------------- |
| `CAVE_DATASTACK`                |      `flywire_fafb_public` | 公共 CAVE datastack                      |
| `FLYWIRE_DATASET`               |                   `public` | fafbseg 数据集                           |
| `FLYWIRE_MATERIALIZATION`       |                   `latest` | 查询物化版本                             |
| `FLYWIRE_LOD`                   |                        `2` | mesh 细节等级                            |
| `FLYWIRE_SKELETON_METHOD`       |                     `auto` | 骨架策略                                 |
| `FLYWIRE_SKELETON_DATASET`      |                      `783` | 公共骨架 release                         |
| `FLYWIRE_CACHE_DIR`             |       `data/cache/flywire` | FlyWire/绘图库缓存                       |
| `FLYWIRE_MIRROR_TEMPLATE`       |                  `FLYWIRE` | Navis 镜像模板                           |
| `CAVE_PAGE_SIZE`                |                    `50000` | 单页查询行数                             |
| `CAVE_MAX_ROWS`                 |                   `500000` | 查询安全上限                             |
| `CAVE_ALLOW_MOCK_DATA`          |                    `False` | 禁止伪造数据                             |
| `CAVE_FALLBACK_TO_CODEX`        |                     `True` | CAVE 传输失败时切到 FlyWire 官方静态发布 |
| `CAVE_FAILURE_COOLDOWN_SECONDS` |                      `300` | 避免在已知故障期间反复等待失败连接       |
| `CODEX_DATASET`                 |                     `fafb` | FlyWire Codex 官方下载数据集             |
| `CODEX_SNAPSHOT`                |                      `783` | 与公开 FAFB 快照绑定                     |
| `CODEX_CACHE_DIR`               | `data/cache/flywire/codex` | 官方静态文件本地缓存                     |
| `NEURO_DEBUG`                   |                    `False` | 避免 IDE 通用`DEBUG` 冲突              |

配置类使用现代 `SettingsConfigDict`，并保留旧版 Pydantic 兼容分支。文件：`src/utils/config.py`。

### 2.3 FlyWire/CAVE 数据服务

`src/services/flywire_service.py` 已成为统一真实数据入口：

- 延迟初始化 CAVEclient/fafbseg，降低普通启动成本。
- 统一返回 data source、datastack、dataset、materialization、skeleton release。
- 表查询支持服务端精确过滤、分页、最大行数和 `truncated` 标志。
- root ID 标准化、有效性验证和 Neuroglancer URL。
- 上下游连接聚合，移除背景 ID `0` 和自身 autapse。
- 真实核坐标、层级注释、脑区突触、递质分布、mesh、骨架和突触。
- 公共 FlyWire 无 L2 cache 或预计算骨架为空时，从同一真实 mesh 现场骨架化。
- 使用 `flybrains.FLYWIRE` 模板执行 `navis.mirror_brain`。
- AL→MB 等查询明确标注为“两个脑区都有 presynaptic sites 的投射候选”，不冒充直接脑区间突触数。
- 远程失败统一抛出 `FlyWireDataError`，不再生成随机结果。

### 2.4 3D 可视化重构

`src/services/visualization_3d.py` 提供统一 `visualize()` 管线：

| 模式         | 数据及样式                   | 输出       |
| ------------ | ---------------------------- | ---------- |
| `mesh`     | 真实 mesh；可叠加浅灰全脑    | HTML + PNG |
| `skeleton` | 预计算骨架或真实 mesh 骨架化 | HTML + PNG |
| `synapses` | 灰骨架；红色 pre、青色 post  | HTML + PNG |
| `mirror`   | 黑色原始、红色镜像           | HTML + PNG |
| `circuit`  | 多 root ID 真实骨架          | HTML + PNG |

细节优化：

- `navis.plot3d(backend="plotly")` 输出可旋转缩放的独立 HTML。
- `navis.plot2d` + Matplotlib 输出 220 DPI PNG。
- 修复 neuron/volume 内部分组引起的颜色错位，确保脑模板为灰色、神经元为红色。
- 突触模式使用中性灰骨架并放大点，使红/青输入输出点清晰可见。
- 支持 neuropil、全脑模板、LOD、多个 root ID 和自定义导出路径。
- 记录生成时间、形态数、突触数、镜像状态、表示方式和警告。
- 保留旧函数作为兼容包装，统一转发到新管线。

### 2.5 Agent、路由和工具

- FlyWire Agent 支持真实 mesh、骨架、突触、镜像和多神经元请求。
- Agent 直接返回 HTML/PNG 路径与 provenance，无需 LLM 二次包装元数据。
- Coordinator 对 CAVE/可视化意图显式路由，避免误送 SQL。
- 强化失败状态识别，避免错误结果被包装为成功。
- 工具 schema 与真实参数同步，删除“模拟/随机”描述。

文件：`src/agents/flywire_agent.py`、`src/agents/coordinator.py`、`src/tools/definitions.py`、`src/schemas/models.py`。

### 2.6 API、UI 和 CLI

- 新增 `POST /visualize/flywire` 统一生成接口。
- 新增 `GET /visualize/artifact/{filename}` 预览/下载接口。
- Streamlit 分析页支持 root ID、模式、materialization、LOD、neuropil、全脑、镜像和 PNG 开关。
- UI 支持 HTML iframe、PNG 预览、下载链接和数据来源展示。
- `tools/show_3d.py` 支持相同能力，可脱离完整系统直接演示。

文件：`src/llm/api.py`、`ui/api_utils.py`、`ui/components.py`、`ui/config.py`、`ui/state.py`、`tools/show_3d.py`。

### 2.7 可靠性和测试基础设施

- `MemoryStore` 增加 `close()` 和上下文管理器，避免 Windows Chroma SQLite 文件锁。
- 修复测试、benchmark 和脚本直接启动时的项目导入路径。
- 导入检查出现任何 `FAIL:` 时返回非零退出码。
- 更新 Coordinator mock 测试以匹配当前路由。
- 增加“远程失败时不得创建 demo/random artifact”测试。
- 更新 CAVE 脚本字段、计数、autapse 检查和退出状态。

文件包括：

- `src/retrieval/memory_store.py`
- `tests/run_all.py`
- `tests/smoke/verify_imports.py`
- `tests/smoke/verify_fafbseg.py`
- `tests/smoke/verify_visualization_3d.py`
- `tests/unit/test_coordinator.py`
- `tests/unit/test_memory_store.py`
- `tests/unit/test_flywire_service.py`
- `tests/unit/test_visualization_3d.py`
- `tests/integration/test_cave_live.py`
- `tests/integration/verify_coordinator_batch.py`
- `scripts/test_cave_full.py`、`scripts/test_cave_pathway.py`、`scripts/test_flywire.py`
- `tools/benchmark.py`

### 2.8 文档

- `README.md` 和 `QUICKSTART.md` 更新 Python 3.12、真实 FlyWire 和新入口。
- `docs/developer_guide.md` 更新数据链路、API、模式和维护说明。
- 新增 `docs/cave_visualization.md` 与 `docs/CAVE_API_TEST_RECORD.md`。

## 3. 验证结果

| 验证项                     |                         结果 | 覆盖范围                                                    |
| -------------------------- | ---------------------------: | ----------------------------------------------------------- |
| 单元测试                   |                `50 passed` | 数据服务、回退、可视化、Coordinator、MemoryStore、Brian2 等 |
| CAVE-first 韧性在线测试    |                 `3 passed` | CAVE 探测、Codex 官方回退、元数据、连接、脑区、递质         |
| 严格 CAVE/fafbseg 在线测试 | 上游证书异常，保留为诊断套件 | 不允许用关闭 TLS 校验换取假成功                             |
| Python 编译                |                         通过 | `src`、`ui`、`tools`、`scripts`、`tests`          |
| `pip check`              |                         通过 | 无损坏依赖                                                  |
| 核心模块导入               |                         通过 | LLM、SQL、仿真、Agent、Coordinator、MemoryStore             |
| API 冒烟                   |                         通过 | 根接口、统一可视化、artifact 路由                           |
| mesh + 全脑                |                         通过 | 浅灰脑模板 + 红色真实神经元                                 |
| 突触                       |                         通过 | 灰骨架 + 红/青突触                                          |
| 镜像                       |                         通过 | 黑色原始 + 红色镜像                                         |

在线测试覆盖 CAVE 表、上下游、核坐标、注释、neuropil、递质、AL/MB 投射候选、root 验证、Neuroglancer URL、mesh、骨架、突触和镜像。仅有 fafbseg 内部 `datetime.utcnow()` 弃用警告，不影响当前功能。

## 4. 演示准备

```powershell
cd E:\计算机学习\LLM\Neuro\NeuroSystem
& .\.venv\Scripts\Activate.ps1
```

如未建立环境：

```powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

`.env` 至少确认：

```env
CAVE_DATASTACK=flywire_fafb_public
FLYWIRE_DATASET=public
FLYWIRE_MATERIALIZATION=latest
FLYWIRE_SKELETON_DATASET=783
CAVE_ALLOW_MOCK_DATA=False
NEURO_DEBUG=False
```

3D 案例沿用已验证的形态 root ID `720575940630479697`；CAVE/Codex v783
元数据与连接演示使用快照内 root ID `720575940596125868`。root ID 与 release 绑定，
不要把不同 materialization 的 ID 混作同一版本。

## 5. 可直接使用的演示案例

### 案例 1：真实 mesh + 全脑背景（对应 p1）

```powershell
python tools/show_3d.py 720575940630479697 `
  --mode mesh --brain `
  --output-dir data/visualizations --open
```

预期：浅灰全脑、红色真实神经元、可交互 HTML；控制台显示 `FlyWire CAVE/fafbseg` 和 `demo=False`。

结果：

```text
data/visualizations/flywire_720575940630479697_mesh.html
data/visualizations/flywire_720575940630479697_mesh.png
```

### 案例 2：真实骨架 + 输入/输出突触（对应 p2）

```powershell
python tools/show_3d.py 720575940630479697 `
  --mode synapses `
  --output-dir data/visualizations --open
```

预期：灰骨架、红色 presynaptic sites、青色 postsynaptic sites。

```text
data/visualizations/flywire_720575940630479697_synapses.html
data/visualizations/flywire_720575940630479697_synapses.png
```

### 案例 3：左右脑镜像（对应 p3/p4）

```powershell
python tools/show_3d.py 720575940630479697 `
  --mode mirror `
  --output-dir data/visualizations --open
```

预期：黑色原始骨架、红色 `flybrains.FLYWIRE` 模板镜像。

```text
data/visualizations/flywire_720575940630479697_mirror.html
data/visualizations/flywire_720575940630479697_mirror.png
```

### 案例 4：Streamlit 页面

```powershell
python main.py
```

- API：`http://127.0.0.1:8000`
- UI：`http://localhost:8501`

进入“分析/系统状态 → FlyWire / Navis 可视化”：

1. Root ID 输入 `720575940630479697`。
2. 依次选择 `mesh`、`synapses`、`mirror`。
3. mesh 勾选“全脑背景”，保持“导出 PNG”。
4. 点击“生成真实可视化”。

页面展示 HTML、PNG、下载链接和 provenance；文件保存在 `data/visualizations/`。

### 案例 5：聊天中的 CAVE 查询

UI 数据源选择 `CAVE`，依次输入：

```text
查询神经元 720575940596125868 的上下游连接
它的下游呢？
查找nt_type为GABA且super_class为sensory的神经元，列出前5个
AL脑区的神经递质分布
查询 AL 到 MB 的投射候选神经元
神经元分类统计
```

演示要点：结果来自 `flywire_fafb_public`；上下游不含 ID `0` 和 autapse；AL/MB 明确标记为投射候选而不是直接脑区间突触数。在线数字会随 materialization 更新。

### 案例 6：FastAPI 调用

启动 API：

```powershell
python main.py api
```

另开 PowerShell：

```powershell
$body = @{
  root_ids = @(720575940630479697)
  mode = "mirror"
  dataset = "public"
  materialization = "latest"
  lod = 2
  mirror = $false
  include_brain = $false
  neuropils = @()
  export_html = $true
  export_png = $true
} | ConvertTo-Json

$result = Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/visualize/flywire" `
  -Method Post -ContentType "application/json" -Body $body

$result | ConvertTo-Json -Depth 6
```

响应应包含 `html_path`、`png_path`、`artifact_urls`、`data_source`、`dataset`、`materialization`、`skeleton_dataset` 和 `demo_mode=false`。下载地址格式：

```text
http://127.0.0.1:8000/visualize/artifact/<文件名>
```

### 案例 7：自动化测试

```powershell
# 离线单元测试，当前预期 50 passed
python -m pytest tests/unit -q --basetemp .pytest-demo

# CAVE-first + 官方 Codex 后备，预期 3 passed
$env:RUN_CAVE_LIVE = "1"
$env:NEURO_DEBUG = "False"
python -m pytest tests/integration/test_flywire_resilient_live.py -v --tb=short

# 严格实时 CAVE/fafbseg 诊断；仅在 FlyWire 证书恢复后应全部通过
$env:RUN_CAVE_STRICT_LIVE = "1"
python -m pytest tests/integration/test_cave_live.py -v --tb=short

# 导入、真实数据契约、依赖
python tests/smoke/verify_imports.py
python tests/smoke/verify_visualization_3d.py
python -m pip check
```

## 6. 所有结果存储位置

| 结果                 | 默认位置                                             | 说明                                    |
| -------------------- | ---------------------------------------------------- | --------------------------------------- |
| 3D 交互结果          | `data/visualizations/*.html`                       | Plotly 独立 HTML                        |
| 3D 静态结果          | `data/visualizations/*.png`                        | 220 DPI PNG                             |
| API 下载             | `/visualize/artifact/{filename}`                   | 实际文件仍在`data/visualizations/`    |
| Brian2 代码          | `data/output/simulation_YYYYMMDD_HHMMSS_ffffff.py` | Runner 唯一保存并执行的脚本             |
| Brian2 图片          | `data/output/<脚本名>_result.png`                  | 每次仿真独立命名，不覆盖旧结果          |
| 登录用户对话         | `data/conversations/<用户名>.json`                 | 跨会话保存                              |
| Chroma 记忆          | `data/chroma/chroma.sqlite3`                       | 对话/检索向量数据                       |
| FlyWire 官方静态缓存 | `data/cache/flywire/codex/*.csv.gz`                | Codex FAFB v783；运行时缓存，不提交 Git |
| 系统日志             | `logs/neurosystem.log`                             | API、Agent、CAVE 和异常日志             |
| 在线测试记录         | `docs/CAVE_API_TEST_RECORD.md`                     | 本轮验证摘要                            |
| 可视化指南           | `docs/cave_visualization.md`                       | 模式、API、CLI、排错                    |
| 本汇报               | `docs/OPTIMIZATION_REPORT.md`                      | 全部优化和案例                          |
| pytest 结果          | 默认输出到终端                                       | 需要时可自行重定向留档                  |

3D 命名规则：

```text
flywire_<root-id或多个ID>_<mode>.html
flywire_<root-id或多个ID>_<mode>.png
```

超过四个 root ID 时，文件名使用前四个 ID 并增加 `plusN`。

### 本轮已生成的真实验证副本

```text
E:\tmp\neurosystem-viz-validation\flywire_720575940630479697_mesh.html
E:\tmp\neurosystem-viz-validation\flywire_720575940630479697_mesh.png
E:\tmp\neurosystem-viz-validation\flywire_720575940630479697_synapses.html
E:\tmp\neurosystem-viz-validation\flywire_720575940630479697_synapses.png
E:\tmp\neurosystem-viz-validation\flywire_720575940630479697_mirror.html
E:\tmp\neurosystem-viz-validation\flywire_720575940630479697_mirror.png
```

这些是人工目视验证副本；UI/API/默认 CLI 新产物位于 `data/visualizations/`。

## 7. 演示注意事项

- 独立 HTML 内含 Plotly JavaScript，文件可能达到数 MB 或数十 MB。
- 首次加载全脑模板、下载 mesh 或现场骨架化会较慢。
- root ID 可能随 materialization 更新，stale 时先执行 `validate_root_ids` 或在线测试。
- 神经元大小和位置由真实坐标决定，不会为模仿参考图而改变科学坐标。
- CAVE 遇到 SSL、超时、Ingress 或连接异常时自动使用 FlyWire Codex 官方静态发布；
  两者都不可用才明确失败，且永不生成 mock 数据。
- 不带 FlyWire root ID 的 Brian2 请求会明确标记为本地演示电路；带 root ID 的请求只使用真实 CAVE 连接数据。

## 8. Brian2 仿真专项修复（2026-07-25）

### 已查明并修复的问题

| 问题                              | 根因                                                                      | 修复结果                                          |
| --------------------------------- | ------------------------------------------------------------------------- | ------------------------------------------------- |
| 默认执行路径找不到脚本            | 输出目录为相对路径，同时又作为子进程工作目录，路径被重复拼接              | Runner 全面使用绝对路径                           |
| AdEx 无法运行                     | `w` 重复定义且量纲错误，适应电流没有进入膜电位方程                      | 按 Brian2 官方量纲形式重写 AdEx 方程与 reset      |
| Izhikevich 无法运行               | 修改不存在的`defaultclock.units`，并混用了 LIF 的阈值、reset 和状态变量 | 使用模型专属方程、阈值、reset、初始化和监视变量   |
| 只有兴奋或抑制连接时失败          | 创建了空`Synapses` 对象却未调用 `connect()`                           | 仅在对应连接列表非空时创建 Synapses               |
| Windows 出现 Cython 缓存/编译问题 | 默认 codegen 需要用户缓存目录和编译器                                     | 生成脚本固定使用 Brian2 NumPy codegen             |
| 图形窗口阻塞或无桌面环境失败      | 使用交互式 matplotlib 和`plt.show()`                                    | 固定 Agg 后端，保存后关闭 figure                  |
| 多次运行覆盖结果或失败返回旧图    | PNG 使用固定文件名且 Runner 未区分本次产物                                | 脚本和 PNG 使用微秒级唯一名称，只返回本次新产物   |
| 同一电路结果不稳定                | 神经元 ID 使用`set`，参数使用全局随机状态                               | 保留输入顺序并采用基于中心 root ID 的局部随机种子 |
| Agent 重复保存脚本                | Generator 保存一次、Runner 又保存一次                                     | 统一由 Runner 保存并执行                          |
| 子进程失败但系统仍报告成功        | Agent 外层固定返回`success=true`                                        | 真实传播 returncode、stderr 和失败状态            |
| 没有 root ID 就无法演示 Brian2    | 仿真分支被 neuron ID 条件包住                                             | 增加明确标注的数据无关本地演示模式                |

### 可直接演示的案例

在项目根目录启动系统后，可在对话框分别输入：

```text
Brian2 仿真 5个神经元 模型 lif 50ms 输入电流 200pA
Brian2 仿真 8个神经元 模型 adex 100ms 输入电流 300pA
Brian2 仿真 6个神经元 模型 izhikevich 100ms 输入电流 20pA
仿真 FlyWire 神经元 720575940630479697 模型 lif 50ms 输入电流 200pA
```

前三个案例不访问 FlyWire，适合在 CAVE 服务或网络不可用时演示 Brian2 本身；返回数据中的 `data_source` 为 `locally generated Brian2 demonstration circuit`、`flywire_based=false`。第四个案例会查询真实上下游连接；CAVE 正常时使用实时物化数据，服务器 SSL/Ingress 故障时使用 FlyWire Codex 官方 v783 连接数据，不会回退到伪造连接。

命令行回归验证：

```powershell
python tests/smoke/verify_simulation_runner.py
python -m pytest tests/unit/test_brian2_simulation.py -q --basetemp .pytest-brian-demo
python -m pytest tests/unit -q --basetemp .pytest-all-demo
```

本轮实测结果：Brian2 专项 `8 passed`，当前完整单元测试 `50 passed`；LIF、AdEx、Izhikevich 均在真实 Brian2 子进程中成功运行并生成 PNG。

本轮端到端 AdEx 验证产物：

```text
data/output/simulation_20260725_205854_967112.py
data/output/simulation_20260725_205854_967112_result.png
```

### 可调参数

`.env` 可设置：

```dotenv
DEFAULT_SIMULATION_DURATION=100.0
DEFAULT_SIMULATION_DT=0.1
DEFAULT_INPUT_CURRENT=20.0
SIMULATION_TIMEOUT_SECONDS=120
SIMULATION_MAX_NEURONS=500
```

## 9. 下一阶段建议与未实施项

1. 大型 mesh/骨架/突触持久缓存及失效策略。
2. 长时间渲染异步任务、进度、取消和历史列表。
3. 历史 root ID 到 current/materialization root 的自动映射。
4. 严格 pre/post compartment 的直接脑区间连接口径。
5. 长时间或大规模 Brian2 仿真的异步队列、进度和取消。
6. C 类：API 认证、权限、CORS 白名单、artifact 访问控制。
7. C 类：历史 HTML、日志、数据库和运行时文件的版本治理。

第 6、7 项仍按审批要求未修改。

## 10. 建议的 10 分钟现场汇报顺序

1. 案例 1：浅灰全脑 + 红色真实 mesh。
2. 案例 2：灰骨架 + 红/青突触。
3. 案例 3：旋转黑/红镜像 HTML。
4. UI 执行“AL脑区的神经递质分布”和“AL 到 MB 投射候选”。
5. 展示 API 返回的 `data_source`、`materialization`、`demo_mode=false`。
6. 运行真实在线测试，证明 CAVE/fafbseg 能力可用。

本轮优化不只是改变图形外观，还完成了数据真实性、科学口径、来源追踪、错误诊断，以及 UI/API/CLI/测试闭环的整体强化。

## 11. CAVE-first 与 UI 交互专项强化（2026-07-26）

### 11.1 问题复盘与解决结果

| 原体验问题                    | 查明的根因                                                                              | 当前处理                                                                                                                                      |
| ----------------------------- | --------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| DeepSeek 只解释、不执行       | 工具 schema 过窄；多步链路只把文本摘要传给模型；默认路由仍可能落到 SQL                  | 使用`deepseek-v4-flash` 的原生 function calling；新增统一 `cave_query` 结构化工具；明确科学数据默认走 CAVE；工具真实结果同时传给模型和 UI |
| CAVE 连接失败                 | FlyWire 上游返回错误的 Ingress 证书；CAVEclient 构造失败后原始 SSL 错误被丢失           | 保留初始化错误；识别 SSL/连接/超时/502–504；300 秒冷却；自动切换 FlyWire Codex 官方发布；不关闭 TLS                                          |
| 连续对话理解差                | UI 未把当前对话历史发送给 API；Coordinator 的向量历史会覆盖显式历史；短续问没有实体解析 | UI 发送最近 12 条消息；显式历史与检索记忆合并；续问自动复用最近 root ID/脑区                                                                  |
| 案例外问题无法处理            | 关键词分支承担了过多规划；工具无法表达筛选、统计、脑区或状态操作                        | DeepSeek 可从通用问题选择 8 类只读 FlyWire 操作；常见筛选、root 信息、连接、脑区和状态另有确定性直达路径；开放概念问题交给 ChatAgent          |
| UI 显示“完成”但没有可用数据 | 多步最终返回时丢弃`structured_data`                                                   | 保留工具结果和`tool_trace`，API `data` 原样传到 Streamlit，结果可渲染成表格并显示来源                                                     |
| 页面操作慢、隐藏页也计算      | 三个 tab 每次 rerun 都执行；健康/设置请求没有短缓存                                     | 使用 Streamlit 1.57 动态 tab、`st.status`、`st.pills`、`st.segmented_control` 和短 TTL 缓存；默认数据源改为 CAVE                        |

### 11.2 当前默认数据链路

```text
用户自然语言 + 最近 12 条对话
  -> Coordinator：续问实体解析 + 意图判断
  -> 明确请求：直接构造只读 cave_query
     复杂请求：deepseek-v4-flash 选择一个或多个工具
  -> FlyWireService：CAVEclient 实时查询（首选）
  -> TLS/连接/Ingress/超时失败
  -> CodexService：codex.flywire.ai 官方 FAFB v783 下载资源（后备）
  -> 结构化 data + provenance + 自然语言回答
  -> FastAPI / Streamlit 表格、来源与状态展示
```

使用的官方接口和依据：

- [CAVEclient API](https://caveclient.readthedocs.io/en/latest/api/caveclient.html)：实时物化表、认证、版本和查询接口。
- [CAVE authentication](https://caveclient.readthedocs.io/en/latest/guide/authentication.html)：保留官方认证与 TLS 机制。
- [FlyWire Codex FAQ](https://codex.flywire.ai/faq)：CAVE 是动态数据入口，Codex 提供定期更新的静态快照和程序化下载。
- [FlyWire Apps](https://flywire.ai/apps)：FlyWire 官方应用与 Codex 入口。
- [FlyWire public v783 guidelines](https://home.flywire.ai/guidelines)：公开 FAFB release 使用约束。

### 11.3 SSL 诊断结论

实测 `prod.flywire-daf.com` 当前返回的证书为 Kubernetes Ingress 默认假证书：

```text
Subject / Issuer: CN=Kubernetes Ingress Controller Fake Certificate, O=Acme Co
SAN: ingress.local
```

它既不是目标域名证书，也不是应加入本机信任库的合法自签名 CA。把它导入信任库或设置
`verify=False` 都会降低安全性，而且不能修复域名不匹配。因此代码采用安全降级：TLS 校验
始终开启，实时入口恢复后自动重新尝试；故障期间使用同属 FlyWire 官方的 Codex v783 数据。

### 11.4 已实测的 UI 演示案例

启动：

```powershell
python main.py
```

在 UI 中选择默认的 `CAVE` 数据源，然后依次输入：

```text
CAVE连接状态
查询720575940596125868的信息
它的下游呢？
查找nt_type为GABA且super_class为sensory的神经元，列出前5个
AL到MB的通路
解释为什么突触数不能直接等同于连接强度
```

预期演示点：

1. 状态查询显示 `live_cave=false` 时仍显示 `fallback_available=true`，并声明 TLS 未关闭。
2. 神经元信息显示 `data_source=FlyWire Codex official static release`、`snapshot=783`。
3. “它的下游呢？”无需重复 ID；实测自动复用 `720575940596125868`，返回 19 个满足阈值的下游伙伴。
4. GABA + sensory 筛选实测找到 304 个匹配项，按要求只返回前 5 个。
5. 数据型问题会执行工具；概念型问题仍可直接解释，不再受示例列表限制。

### 11.5 当前验证记录

```text
单元测试：50 passed
CAVE-first 韧性在线测试：3 passed
FastAPI /health：HTTP 200
Streamlit /_stcore/health：HTTP 200
Streamlit AppTest（登录页）：0 exception
Streamlit AppTest（已登录聊天页）：0 exception，默认 source=cave
真实 UI 查询：结构化结果已保存到会话消息，data 非空
真实 DeepSeek：deepseek-v4-flash 正确调用 cave_query/search_neurons
真实连续 API：神经元信息成功；续问下游成功，root ID 正确，19 个下游伙伴
```

严格实时 `tests/integration/test_cave_live.py` 仍作为上游健康诊断，不把官方服务器的错误证书
伪装成“测试通过”。应用可用性由 `test_flywire_resilient_live.py` 覆盖。

### 11.6 本专项结果与缓存位置

| 内容                       | 位置                                                                 |
| -------------------------- | -------------------------------------------------------------------- |
| Codex 神经元主表           | `data/cache/flywire/codex/neurons_fafb_783.csv.gz`                 |
| Codex 分类                 | `data/cache/flywire/codex/classification_fafb_783.csv.gz`          |
| Codex 合并细胞类型         | `data/cache/flywire/codex/consolidated_cell_types_fafb_783.csv.gz` |
| Codex 坐标                 | `data/cache/flywire/codex/coordinates_fafb_783.csv.gz`             |
| Codex 连接                 | `data/cache/flywire/codex/connections_princeton_fafb_783.csv.gz`   |
| UI 持久对话                | `data/conversations/<用户名>.json`                                 |
| 语义记忆                   | `data/chroma/chroma.sqlite3`                                       |
| CAVE/DeepSeek/API 运行日志 | `logs/neurosystem.log`                                             |
| CAVE 回退在线测试          | `tests/integration/test_flywire_resilient_live.py`                 |
| 严格 CAVE 诊断测试         | `tests/integration/test_cave_live.py`                              |
| 本汇报                     | `docs/OPTIMIZATION_REPORT.md`                                      |

Codex 缓存属于可重新下载的运行时文件，已加入 `.gitignore`；删除后首次查询会从官方接口重新获取。

## 12. Navis 四模式 SSL 故障专项修复（2026-07-26）

### 12.1 根因与修复结果

`mesh` 能运行而 `skeleton`、`synapses`、`circuit`、`mirror` 失败，并不是 Navis 渲染器本身的问题。
原调用把 root ID 列表传给 `fafbseg.flywire.get_skeletons`；`fafbseg` 的多 ID 分支会先通过
CAVE `/materialize/version` 检查 ID，而该服务器当前返回不可信的自签名证书。单 ID 分支则可以
直接读取 FlyWire 官方 v783 预计算骨架，不需要该 CAVE 检查。

当前链路如下：

```text
skeleton / mirror / circuit
  -> 每个 root ID 单独读取官方 v783 预计算 skeleton
  -> 某 ID 在 v783 没有预计算骨架
  -> 获取该 ID 的真实 mesh
  -> live public segmentation 遇到 SSL 故障
  -> 官方 flat_783 mesh
  -> navis.skeletonize(mesh)
  -> Navis 渲染 / mirror_brain

synapses
  -> 使用上述形态链路
  -> 首选 fafbseg/CAVE 实时突触
  -> SSL/连接/Ingress/超时失败
  -> 官方 Codex v783 synapse_coordinates
  -> 按 root ID 分块过滤，不把完整大表加载进内存
  -> pre 红色、post 青色、内部连接紫色
```

安全约束保持不变：没有加入 `verify=False`，没有导入错误的 Ingress 证书，也没有生成 mock 神经元。
返回结果新增 `skeleton_strategy`、`morphology_fallback`、`synapse_fallback`、
`synapse_data_source`、`synapse_materialization` 等字段，UI 可以说明本次实际使用的数据源。

参考依据：

- [fafbseg 获取 FlyWire 神经元](https://fafbseg-py.readthedocs.io/en/latest/source/tutorials/flywire_neurons.html)
- [fafbseg skeletonize 源码](https://fafbseg-py.readthedocs.io/en/latest/_modules/fafbseg/flywire/skeletonize.html)
- [FlyWire Codex FAQ](https://codex.flywire.ai/faq)
- [FlyWire Codex 开源项目](https://github.com/murthylab/codex)

### 12.2 已完成的真实验证

```text
单元测试：60 passed
本专项 FlyWire/Codex/Navis 回归测试：23 passed
skeleton（官方预计算 v783）：成功
skeleton（UI 默认 ID，flat_783 mesh 骨架化）：成功
mirror（UI 默认 ID，flat_783 mesh 骨架化后镜像）：成功
circuit（两个 v783 root ID）：成功
synapses（CAVE SSL 失败后 Codex v783 坐标）：成功
UI 同路径 `/visualize/flywire` skeleton：成功，HTML/PNG artifact 均为 HTTP 200
UI 同路径 `/visualize/flywire` synapses：成功，14 个坐标，`synapse_fallback=true`
```

用于验证的 root ID：

- `720575940596125868`：v783 预计算骨架及突触坐标演示。
- `720575940608552405`：与上一 ID 一起演示多神经元 circuit。
- `720575940630479697`：UI 默认 ID；演示预计算骨架缺失后从真实 flat_783 mesh 自动骨架化。

### 12.3 UI 演示案例

启动系统并进入“FlyWire / Navis 可视化”：

```powershell
python main.py
```

依次演示：

1. 输入 `720575940596125868`，选择 `skeleton`：展示官方 v783 预计算骨架。
2. 输入 `720575940630479697`，选择 `skeleton`：展示 flat_783 真实 mesh 自动骨架化。
3. 输入 `720575940596125868`，选择 `synapses`：展示灰色骨架及红/青突触坐标。
4. 输入 `720575940630479697`，选择 `mirror`：展示原始黑色与镜像红色形态。
5. 输入 `720575940596125868, 720575940608552405`，选择 `circuit`：展示两神经元电路。

首次触发 `synapses` 的 Codex 回退时需要下载约 317 MB 官方压缩坐标文件；UI 已给出提示，
后续复用本地缓存。若 root ID 不属于 v783，系统仍渲染真实形态，并明确警告该快照没有突触坐标。

### 12.4 本专项结果存储位置

| 内容                       | 位置                                                                                                                  |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| UI/API 默认 HTML 和 PNG    | `data/visualizations/flywire_<root-id>_<mode>.html/.png`                                                            |
| Codex v783 突触坐标缓存    | `data/cache/flywire/codex/synapse_coordinates_fafb_783.csv.gz`                                                      |
| fafbseg/Navis 运行缓存     | `data/cache/flywire/`                                                                                               |
| 在线验证副本               | `E:\tmp\neurosystem-viz-validation\`                                                                                |
| 突触在线验证成功输出       | `synapse-validation-v2.stdout.log`                                                                                  |
| 突触在线验证成功进度       | `synapse-validation-v2.stderr.log`                                                                                  |
| 首次发现官方空值的诊断记录 | `synapse-validation.stdout.log`、`synapse-validation.stderr.log`                                                  |
| 运行日志                   | `logs/neurosystem.log`                                                                                              |
| 回归测试                   | `tests/unit/test_flywire_service.py`、`tests/unit/test_codex_service.py`、`tests/unit/test_visualization_3d.py` |
| 本汇报                     | `docs/OPTIMIZATION_REPORT.md`                                                                                       |

本轮在线验证已生成：

```text
E:\tmp\neurosystem-viz-validation\flywire_720575940596125868_skeleton.html
E:\tmp\neurosystem-viz-validation\flywire_720575940630479697_skeleton.html
E:\tmp\neurosystem-viz-validation\flywire_720575940630479697_mirror.html
E:\tmp\neurosystem-viz-validation\flywire_720575940596125868-720575940608552405_circuit.html
E:\tmp\neurosystem-viz-validation\flywire_720575940596125868_synapses.html
```

UI/API 路径的最新产物位于：

```text
data/visualizations/flywire_720575940630479697_skeleton.html
data/visualizations/flywire_720575940630479697_skeleton.png
data/visualizations/flywire_720575940596125868_synapses.html
```

## 13. Streamlit 启动环境错配修复（2026-07-27）

### 13.1 问题原因

系统 PATH 中同时存在多个 Streamlit：项目 `.venv` 为 `1.60.0`，而
`E:\python 3.4` 中为 `1.53.1`。原 `main.py` 通过裸命令
`streamlit run ui/app.py` 启动前端，Windows 因此命中了旧版本。
UI 使用了 Streamlit 1.57+ 的 `st.chat_input(submit_mode="stop")` 和动态 tabs API，
所以首先出现 `ChatMixin.chat_input() got an unexpected keyword argument 'submit_mode'`。

### 13.2 修复方式

- `main.py` 现在优先解析项目 `.venv` 的 Python。
- API 与 UI 使用同一个项目解释器。
- Streamlit 改为 `<项目Python> -m streamlit run <绝对app路径>`，不再通过 PATH 查找裸命令。
- 保留 `submit_mode="stop"` 等新版本功能，没有通过删除功能迁就错误环境。
- 增加启动命令回归测试，防止重新引入全局 Streamlit 污染。

正确启动方式：

```powershell
python main.py
```

也可显式启动 UI：

```powershell
.\.venv\Scripts\python.exe -m streamlit run ui\app.py
```

不要在未激活项目环境时使用裸命令 `streamlit run ui/app.py`。

### 13.3 验证结果

```text
实际解析的 Streamlit：1.60.0
Streamlit /_stcore/health：HTTP 200 ok
FastAPI /health：HTTP 200
登录页 AppTest：0 exception
登录后主页面 AppTest：0 exception
完整单元测试：62 passed
```
