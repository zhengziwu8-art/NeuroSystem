# CAVE API 测试记录

## 2026-07-24 重构基线

- Datastack：`flywire_fafb_public`
- 已知 root ID：`720575940630479697`
- 可见公共表：`hierarchical_neuron_annotations`、`neuron_information_v2`、
  `synapses_nt_v1`、`nuclei_v1`、`proofread_neurons`、`fly_synapses_neuropil_v6`
- CAVE 基础只读检查：上下游、核坐标、注释和 neuropil 表查询成功。
- 重构前发现公共 client 不提供 `client.mesh`；mesh 必须经 `fafbseg.flywire.get_mesh_neuron` 获取。
- 重构前的随机 mesh/骨架/突触 fallback 已删除。
- 完整在线回归：`3 passed`；覆盖表、连接、位置、注释、脑区、递质、通路、mesh、骨架、突触与镜像。
- 真实渲染目视检查：浅灰全脑 + 红色 mesh、灰骨架 + 红/青突触、黑/红镜像均成功输出 PNG/HTML。

自动化验证以 `tests/integration/test_cave_live.py` 为准。在线服务结果会随 FlyWire
materialization 更新，因此文档不固化上下游数量；测试只检查非空、结构、来源及自突触过滤等稳定性质。

运行：

```powershell
$env:RUN_CAVE_LIVE="1"
python -m pytest tests/integration/test_cave_live.py -v
```

若测试失败，保留 pytest 输出中的当前 materialization、依赖版本和具体远程调用错误，
不要用随机数据或静态样本把失败伪装为成功。
