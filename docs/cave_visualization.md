# CAVE / FlyWire 可视化指南

本项目的形态可视化以 FlyWire 公共数据为唯一事实来源。实现参考
[fafbseg FlyWire mirroring 教程](https://fafbseg-py.readthedocs.io/en/latest/source/tutorials/flywire_mirror.html)，
由 `fafbseg.flywire` 获取数据、Navis 完成神经元变换与绘图、Plotly 输出可交互 HTML。
远程服务或依赖不可用时会返回明确错误，不会生成随机神经元冒充真实结果。

## 数据链路

```text
root ID
  -> CAVEclient: 连接、核坐标、注释、脑区/递质表
  -> fafbseg.flywire: mesh、L2/传统骨架、突触、neuropil、Neuroglancer URL
  -> navis.mirror_brain(template="FLYWIRE"): 左右脑镜像
  -> navis.plot2d: 高清 PNG
  -> navis.plot3d(backend="plotly"): 独立 HTML
```

每次结果包含 `data_source`、`datastack`、`dataset`、`materialization`、`root_ids`、
`skeleton_dataset`、`representation`、`lod`、`mirrored` 和 `demo_mode=false`，便于复现和审计。
公共 datastack 没有 L2 Cache，也不提供 `public` 名称的预计算骨架，因此优先使用最新可用的
release `783` 骨架；若该 root 在该 release 没有有效预计算骨架，则从同一真实 mesh 现场骨架化，
绝不回退到随机或演示数据。可用 `FLYWIRE_SKELETON_DATASET` 显式调整 release。

## 可视化模式

| 模式 | 真实数据 | 典型用途 |
|---|---|---|
| `mesh` | `flywire.get_mesh_neuron` | 单神经元完整表面；可叠加 `flybrains.FLYWIRE` 全脑模板 |
| `skeleton` | `get_l2_skeleton` 或 `get_skeletons` | 轻量形态、分支结构 |
| `synapses` | 骨架 + `get_synapses` | 灰色骨架叠加红色 pre / 青色 post 突触点 |
| `mirror` | 骨架 + `navis.mirror_brain` | 原始黑色、镜像红色，复现参考图效果 |
| `circuit` | 多个真实骨架 | 多 root ID 的形态比较 |

`include_brain=true` 添加半透明全脑背景；`neuropils=["AL_L", "AL_R"]` 可添加指定脑区。

## API

统一接口：`POST /visualize/flywire`

```json
{
  "root_ids": [720575940630479697],
  "mode": "mirror",
  "dataset": "public",
  "materialization": "latest",
  "lod": 2,
  "mirror": false,
  "include_brain": false,
  "neuropils": [],
  "export_html": true,
  "export_png": true
}
```

成功响应提供本地 artifact 路径以及 `/visualize/artifact/...` 下载地址。旧的
`/visualize/neuron/...`、`/synapses`、`/circuit`、`/skeleton`、`/connectivity` 端点仍保留兼容。

## 命令行

```powershell
# mesh + 全脑背景（接近参考图 p1）
python tools/show_3d.py 720575940630479697 --mode mesh --brain --open

# 骨架 + 真实突触（接近参考图 p2）
python tools/show_3d.py 720575940630479697 --mode synapses --open

# 原始/镜像叠加（接近参考图 p3、p4）
python tools/show_3d.py 720575940630479697 --mode mirror --open
```

## CAVE 查询口径

- 上下游连接在服务器端按 root ID 过滤；结果移除 `0` 背景 ID 与自突触。
- 脑区查询使用 `filter_in_dict` 精确名称并分页，不再截取表头若干万行后本地模糊匹配。
- `AL -> MB` 返回的是“在两个脑区都有 presynaptic sites 的投射候选神经元”，不是直接
  region-to-region 突触数；响应中的 `interpretation` 会明确这一科学口径。
- `truncated=true` 表示已触及 `CAVE_MAX_ROWS`，不能把该结果解释为全量计数。

## 测试

```powershell
# 无网络、完全 mock 的行为测试
python -m pytest tests/unit/test_flywire_service.py tests/unit/test_visualization_3d.py -q

# 公共 FlyWire 在线集成测试
$env:RUN_CAVE_LIVE="1"
python -m pytest tests/integration/test_cave_live.py -v
```

在线测试覆盖 CAVE 表、上下游、核坐标、注释、脑区、递质、root ID 新旧验证、
Neuroglancer URL、mesh、骨架、突触和镜像。Mesh 下载和首次 Navis 初始化可能较慢。

## 故障排查

- `fafbseg/navis/flybrains is required`：确认激活 Python 3.12 的项目 `.venv` 并重新安装依赖。
- root ID stale：选择与 materialization 对应的 root ID，或用 `validate_root_ids` 检查。
- PNG 失败但 HTML 成功：响应的 `warnings` 会记录静态渲染错误；通常是 Matplotlib/Navis 后端问题。
- CAVE 403：公共 datastack 不需要私有 FlyWire 权限；确认 `CAVE_DATASTACK=flywire_fafb_public`。
- 不要设置通用 `DEBUG=release` 来控制本项目；使用 `NEURO_DEBUG=True/False`。
