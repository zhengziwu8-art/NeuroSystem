# NeuroSystem 修改记录

**日期**：2026-07-31  
**范围**：链路路由、RAG 策略、UI 交互、3D 可视化内嵌与性能优化

## 2026-08-07 登录界面视觉优化

- 登录页改为独立的响应式居中面板，使用白色表单、深青主色、暖色辅助块和更清晰的品牌层级，减少大面积灰色带来的沉闷感。
- 登录与注册输入框增加 Material 图标和浏览器自动填充语义，提交按钮保持全宽并强化主次操作。
- 样式通过登录页锚点和 `key` 容器限定，不影响登录后的对话、分析与设置界面。
- 增加窄屏布局适配；Streamlit AppTest 验证登录/注册控件完整且无运行异常。

## 2026-08-02 UI 查询反馈与会话标题

- 查询进度改为由后端真实阶段事件驱动：LLM 路由、数据提取/工具执行、结果整理、完成。
- 移除按运行时间自动增长到 88% 的模拟进度，阶段之间只更新精确到毫秒的耗时。
- 每条助手回复保存并显示本次生成耗时，历史会话重新打开后仍可查看。
- 新对话在首轮问答完成后自动提取关键词作为标题；用户手动重命名后不再被自动标题覆盖。

## 2026-08-03 CAVE 模糊脑区连接推荐

- 新增 `cave_query` 的 `region_candidates` 操作。
- 当用户只描述两个脑区之间的连接、没有提供 root ID 时，路由提示要求先检索两个脑区的真实候选 root ID。
- 候选 ID 来自 Codex/FlyWire 元数据；结果会明确要求用户选择后再执行具体 connectivity 查询，禁止 LLM 编造 ID。
- Coordinator 对误选的 root-based connectivity/neuropil summary 也做保护性转换，确保模糊脑区请求进入候选推荐链路。

---

## 1. 当前链路结论

当前项目的主链路已经调整为 **LLM-first**：

```text
用户输入
  -> UI / FastAPI /query
  -> Coordinator.process_query()
  -> LLM 先判断路由与工具
  -> 执行对应 Agent / 工具链
  -> 再由 LLM 做最终自然语言包装
  -> UI 展示可读结果
```

关键点：

- 每次请求都会先交给 LLM 做路由判断。
- 默认不再走“关键词直路由 + 多步工具循环”。
- 最终展示内容必须是自然语言，而不是 JSON 或字段堆砌。

### 代码位置

- `src/agents/coordinator.py`
  - `_route_with_llm()`：让 LLM 选择单一工具/链路。
  - `_execute_route_decision()`：执行该路由决策。
  - `_finalize_chain_response()`：把结构化结果再包装成自然语言。
  - `process_query()`：串起“路由 -> 执行 -> 最终包装”的主流程。

---

## 2. RAG 现状

当前结论是：

- **RAG 模块没有物理删除**。
- **默认热路径不再使用 RAG 检索**。
- 会话历史仍保留，作为短期记忆使用。
- 未来如果需要，可以把 RAG 改造成按需工具，而不是每次请求都自动触发。

### 当前行为

- `rag_enabled` 在主响应 metadata 中标记为 `False`。
- `MemoryStore.query()`、`MemoryStore.save()`、`ContextBuilder`、`CodeRetriever` 这类默认 RAG 路径不再进入主请求链。
- ChatAgent 仅使用当前会话历史 + 系统提示 + LLM。

### 代码位置

- `src/agents/coordinator.py`
- `src/agents/chat_agent.py`
- `ui/components.py`

---

## 3. 自动模式与 CAVE 模式

### 自动模式

- `data_source = auto`
- 由 LLM 自主决定走 `chat` / `cave_query` / `visualize_neuron` / `run_simulation` 等链路。

### CAVE 模式

- `data_source = cave`
- 只是给 LLM 一个路由偏好，不是硬锁死。
- 如果问题明显只是闲聊或概念解释，LLM 仍可以选择 `chat`。

### UI 默认

- UI 侧默认数据源已改为 `auto`。

---

## 4. UI 已完成的交互修复

### 4.1 顶部标签固定

“当前对话 / 分析 / 设置”已改为固定在顶部，不再随滚动消失。

### 4.2 动态计时

原来静态进度条已改为动态显示：

```text
已运行 xx.xxx 秒
```

并且会刷新到毫秒精度。

### 4.3 3D HTML 内嵌

3D 可视化 HTML 已从“只能新窗口打开”改为优先在当前对话消息中通过 iframe 嵌入。

### 代码位置

- `ui/app.py`
- `ui/config.py`
- `ui/components.py`
- `ui/api_utils.py`
- `ui/state.py`

---

## 5. 3D 可视化性能优化

### 主要瓶颈

此前 3D 链路慢，核心不是 LLM，而是 **PNG 静态导出** 和部分重复渲染。

### 当前策略

- 普通 3D 请求默认只生成 HTML。
- PNG 仅在用户明确要求“截图 / 图片 / 静态图 / 导出 PNG”时启用。
- 默认 `lod=3`，优先保证交互速度。
- 如果本地 HTML artifact 已存在，可直接复用，避免重复渲染。

### 代码位置

- `src/services/visualization_3d.py`
- `src/agents/coordinator.py`
- `src/agents/flywire_agent.py`
- `src/tools/definitions.py`
- `src/schemas/models.py`
- `ui/components.py`

---

## 6. 当前 3D HTML 内嵌逻辑

现在 UI 的嵌入优先级是：

1. `html_path` 指向的本地文件
2. 如果旧会话里的 `html_path` 已过期，则按文件名自动回退到当前 `data/visualizations/`
3. `artifact_urls.html` 反推本地 HTML
4. 从后端 URL 拉取 HTML 文本再嵌入
5. 实在不行才用 URL 兜底

### 代码位置

- `ui/components.py`
  - `_artifact_local_path_from_url()`
  - `_html_embed_source()`
  - `_render_3d_html_viewer()`

---

## 7. 已验证结果

### 语法与单测

```powershell
.\.venv\Scripts\python.exe -m py_compile ui\components.py tests\unit\test_ui_results.py
.\.venv\Scripts\python.exe -m pytest tests\unit\test_ui_results.py -q
.\.venv\Scripts\python.exe -m pytest tests\unit\test_visualization_3d.py tests\unit\test_ui_results.py -q
```

结果：

```text
5 passed
12 passed
```

### Streamlit 烟测

- 使用 `AppTest` 构造已登录聊天页。
- 注入本地 3D HTML 消息。
- 结果：`exceptions=0`，`tabs=3`。

### 本机服务

已检测到本机 Streamlit 服务运行在：

```text
http://localhost:8501
```

---

## 8. 备注

- 这份记录以当前代码实际行为为准。
- 旧的“RAG 默认热路径”描述已不再适用。
- 旧的 3D“只能新窗口打开”也已不再是当前状态。
