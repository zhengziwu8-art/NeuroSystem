# 🚀 NeuroSystem 快速开始

> 📅 最后更新: 2026-07-09

5 分钟内从零启动，完成第一条神经科学查询。

---

## 1️⃣ 环境准备

```bash
# 创建虚拟环境（推荐 Python 3.11）
python -m venv .venv
.venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 安装项目为可编辑包（零 sys.path 配置）
pip install -e .
```

## 2️⃣ 配置密钥

```bash
# 复制配置模板
copy .env.example .env
```

编辑 `.env`，填入必要密钥：

```env
DEEPSEEK_API_KEY=sk-你的密钥     # 从 https://platform.deepseek.com 获取
DB_PASSWORD=你的MySQL密码         # MySQL flywire 数据库密码
```

## 3️⃣ 一键启动

```bash
python main.py
```

启动后自动：
1. ✅ 导入业务规则（35 条）到 Chroma
2. ✅ 启动 API 后端（http://127.0.0.1:8000）
3. ✅ 打开 Streamlit 前端（http://localhost:8501）

按 `Ctrl+C` 同时关闭全部服务。

## 4️⃣ 测试查询

在聊天框输入以下问题，验证各链路：

| 测试内容 | 输入 | 预期 | 数据源 |
|---------|------|------|--------|
| **NL2SQL** | `connection 表有多少条记录？` | 返回 `1,048,575` | MySQL |
| **NL2SQL** | `找出发射 GABA 的突触` | 返回含 GABA 的连接表 | MySQL |
| **脑区通路** | `AL脑区到MB脑区的通路数` | 返回 `30,263` | MySQL(新表) |
| **CAVE递质** | `AL脑区的神经递质分布` | ACH 46.9% / GABA 16% | CAVE |
| **CAVE分类** | `神经元分类统计` | 6,934 神经元, 5 类 | CAVE |
| **架构分析** | `分析项目的依赖关系` | 输出模块+类+函数清单 | - |
| **通用问答** | `这个项目是做什么的？` | RAG 增强回答 | - |
| **FlyWire** | `查询神经元 720575940630479697 的下游连接` | 返回 118 个伙伴 | CAVE |

## 5️⃣ 子命令模式

```bash
python main.py api       # 仅后端
python main.py ui        # 仅前端（需先启动 api）
python main.py analyze   # 架构分析并退出
python main.py index     # 重建代码索引
python main.py db        # 检查 MySQL 连接
```

## 6️⃣ 运行测试

```bash
# 单元测试
pytest tests/unit/ -v

# 全链路测试
python scripts/test_full_chain.py

# CAVE 链路测试
python scripts/test_cave_full.py
```

## ❓ 常见问题

**Q: MySQL 连接失败？**
A: 确保 MySQL 服务已启动，`DB_PASSWORD` 配置正确。

**Q: 提示 "DeepSeek API 密钥未配置"？**
A: 在 `.env` 中设置 `DEEPSEEK_API_KEY=sk-...`。

**Q: 脑区通路查询返回 0 条？**
A: 旧表 `connection` 只有 105 万行，绝大多数神经元不在 `names` 表中，导致 JOIN 返回 0。请切换到 **MySQL** 模式 + **新表(2200万)** 重试。新表 `connections_no_threshold` 的 139,003 个神经元 100% 关联到 `names` 表，AL→MB 通路应返回 **30,263 条**。如果问题仍未解决，请检查是否选了旧表。

**Q: FlyWire 查询返回 403？**
A: 当前使用的是 `flywire_fafb_public` 公开数据栈。如果需要生产级数据需申请 `flywire_fafb_production` 权限。

**Q: 规则文件修改后不生效？**
A: 删除 `data/chroma/` 目录重启，Coordinator 会自动重新导入。

## 📚 了解更多

- `docs/architecture.md` — 完整架构文档与调用路径
- `docs/task_rules.md` — 全部业务规则定义

看到以下输出表示成功：

```
You can now view your Streamlit app in your browser.
Local URL: http://localhost:8501
```

### 5.3 验证系统运行

1. 打开浏览器访问 http://localhost:8501
2. 你应该看到神经科学 Agent 的聊天界面
3. API 文档可在 http://localhost:8000/docs 查看

---

## 第六步：开始使用

### 6.1 通过 Web UI 使用

打开 http://localhost:8501，在聊天框中输入你的问题。

### 6.2 示例对话

**查询连接数据：**

```
用户: 查询神经元 720575940621039145 的下游连接
```

**生成仿真代码：**

```
用户: 为神经元 720575940621039145 及其5个最强连接的下游神经元生成Brian2仿真代码
```

**获取3D可视化：**

```
用户: 给我神经元 720575940621039145 的Neuroglancer查看链接
```

---

## 使用场景示例

### 场景 1: 查询神经元连接信息

**输入:**

```
帮我查询 FlyWire 中神经元 720575940621039145 的下游突触连接，只显示突触数大于10的强连接
```

**系统处理流程:**

1. LLM 解析意图 → 识别为连接查询任务
2. 调用 FlyWireService.get_downstream_partners(root_id, threshold=10)
3. 返回下游神经元列表及突触数量
4. 生成 Neuroglancer 可视化链接

**输出:**

```
找到 8 个下游神经元（突触数 > 10）：

| 神经元 ID | 突触数量 | 连接强度 |
|-----------|----------|----------|
| 720575940... | 45 | 强 |
| 720575940... | 32 | 强 |
| ... | ... | ... |

🔗 Neuroglancer 查看链接: https://flywire.ai/...
```

---

### 场景 2: 生成神经网络仿真代码

**输入:**

```
帮我仿真 Ellipsoid Body 区域中与 ID 720575940621039145 相连的环路，运行100ms
```

**系统处理流程:**

1. LLM 解析 → Region: Ellipsoid Body, ID: 720575940621039145, Duration: 100ms
2. 查询该神经元的上下游连接
3. 参数映射：突触数量 → 电导率权重
4. 使用 Jinja2 模板生成 Brian2 代码

**输出:**

```python
# 自动生成的 Brian2 仿真代码
from brian2 import *
start_scope()

# 神经元参数 (来自 FlyWire 数据)
N_neurons = 6  # 1个源神经元 + 5个下游神经元

# LIF 神经元模型
eqs = '''
dv/dt = (I - v) / tau : volt
I : volt
tau : second
'''

# 创建神经元群
neurons = NeuronGroup(N_neurons, eqs, 
                      threshold='v > 10*mV',
                      reset='v = 0*mV',
                      method='exact')

# ... 完整仿真代码
```

---

### 场景 3: 神经科学知识问答

**输入:**

```
什么是突触可塑性？它在果蝇神经系统中有什么作用？
```

**输出:**

```
突触可塑性 (Synaptic Plasticity) 是指突触连接强度随时间和活动模式改变的能力...

在果蝇（Drosophila）神经系统中：
1. 蘑菇体 (Mushroom Body) 中的突触可塑性对气味学习至关重要
2. 多巴胺能神经元调节突触强度变化
3. ...
```

---

## 常见问题解答

### Q1: 无法导入 CAVEclient

**错误信息:**

```
cannot import name 'CAVEclient' from partially initialized module
```

**解决方案:**
检查项目目录中是否有名为 `caveclient.py` 的文件。如果有，请删除或重命名它，因为它与库名冲突。

---

### Q2: DeepSeek API 调用失败

**错误信息:**

```
Error: API key invalid or insufficient balance
```

**解决方案:**

1. 检查 `.env` 文件中的 `DEEPSEEK_API_KEY` 是否正确
2. 登录 https://platform.deepseek.com/ 检查 API 余额
3. 确保网络可以访问 api.deepseek.com

---

### Q3: CAVEclient 认证失败

**错误信息:**

```
CAVEclient: Authentication required
```

**解决方案:**

```bash
# 重新获取令牌
python -c "from caveclient import CAVEclient; CAVEclient(datastack_name='flywire_fafb_production')"
```

然后在浏览器中完成 Google 账户认证。

---

### Q4: FlyWire 数据查询超时

**错误信息:**

```
Request timeout when querying FlyWire
```

**解决方案:**

1. 检查网络连接（某些地区可能需要 VPN）
2. 尝试减小突触阈值参数
3. FlyWire 服务器可能暂时不可用，稍后重试

---

### Q5: Streamlit UI 无法连接到 API

**错误信息:**

```
Connection refused: http://localhost:8000
```

**解决方案:**
确保已在另一个终端中启动了 API 服务器：

```bash
python main.py api
```

---

### Q6: Brian2 仿真代码运行错误

**常见问题:**

1. 缺少 `start_scope()` 调用
2. 单位不匹配（如 mV vs V）

**解决方案:**
系统生成的代码已处理这些问题，如果手动修改代码，请确保：

```python
from brian2 import *
start_scope()  # 每次仿真前调用
# ... 使用正确的单位: 10*mV, 1*ms 等
```

---

## 下一步

### 🎓 深入学习

1. **阅读完整文档** - [README.md](README.md)
2. **了解系统架构** - [系统架构.mermaid](系统架构.mermaid)
3. **查看代码示例** - [templates/](templates/) 目录

### 🔧 定制开发

1. **自定义提示词** - 编辑 `src/llm/prompts.py`
2. **添加新工具** - 在 `src/tools/langchain_tools.py` 中添加
3. **修改仿真模板** - 编辑 `templates/brian2_template.py`
4. **扩展参数映射** - 修改 `src/services/parameter_mapping.py`

### 📚 参考资源

| 资源            | 链接                               |
| --------------- | ---------------------------------- |
| CAVEclient 文档 | https://caveclient.readthedocs.io/ |
| FlyWire 数据库  | https://flywire.ai/                |
| Brian2 文档     | https://brian2.readthedocs.io/     |
| LangChain 文档  | https://python.langchain.com/      |
| DeepSeek API    | https://platform.deepseek.com/docs |

---

## 获取帮助

遇到问题？请检查：

1. **日志文件** - `logs/neurosystem.log` 包含详细错误信息
2. **API 文档** - http://localhost:8000/docs 查看 API 规范
3. **源代码** - `src/agents/neuroscience_agent.py` 是核心 Agent 实现

---

**🎉 恭喜！你已完成系统设置，开始探索果蝇神经连接组吧！**
