# 🚀 神经科学 LLM Agent 系统 - 快速开始指南

本指南将帮助你在 **15 分钟内** 完成系统的安装配置并运行第一个神经科学查询。

---

## 📋 目录

- [系统要求](#系统要求)
- [第一步：环境准备](#第一步环境准备)
- [第二步：安装依赖](#第二步安装依赖)
- [第三步：配置 API 密钥](#第三步配置-api-密钥)
- [第四步：获取 CAVEclient 令牌](#第四步获取-caveclient-令牌)
- [第五步：启动系统](#第五步启动系统)
- [第六步：开始使用](#第六步开始使用)
- [使用场景示例](#使用场景示例)
- [常见问题解答](#常见问题解答)
- [下一步](#下一步)

---

## 系统要求

| 要求               | 说明                                    |
| ------------------ | --------------------------------------- |
| **操作系统** | Windows 10/11, macOS, Linux             |
| **Python**   | 3.10 或 3.11 （推荐使用 Conda）         |
| **内存**     | 至少 8GB RAM                            |
| **网络**     | 需要访问 DeepSeek API 和 FlyWire 数据库 |
| **账户**     | Google 账户（用于 CAVEclient 认证）     |

---

## 第一步：环境准备

### 1.1 安装 Anaconda（如果尚未安装）

从 https://www.anaconda.com/download 下载并安装 Anaconda。

### 1.2 创建 Conda 虚拟环境

```bash
# 创建名为 Neurosystem 的环境，使用 Python 3.11
conda create -n Neurosystem python=3.11 -y

# 激活环境
conda activate Neurosystem
```

### 1.3 进入项目目录

```bash
# Windows
cd e:\计算机学习\LLM\NeuroSystem

# Linux/Mac
cd /path/to/NeuroSystem
```

---

## 第二步：安装依赖

### 2.1 安装 Python 包

```bash
# 安装所有依赖
pip install -r requirements.txt
```

### 2.2 验证关键库安装

```bash
# 验证 CAVEclient
python -c "from caveclient import CAVEclient; print('✓ CAVEclient 安装成功')"

# 验证 Brian2
python -c "from brian2 import *; print('✓ Brian2 安装成功')"

# 验证 LangChain
python -c "from langchain_openai import ChatOpenAI; print('✓ LangChain 安装成功')"
```

---

## 第三步：配置 API 密钥

### 3.1 创建环境配置文件

```bash
# Windows
copy .env.example .env

# Linux/Mac
cp .env.example .env
```

### 3.2 编辑 .env 文件

使用文本编辑器打开 `.env` 文件，配置以下内容：

```env
# ========================================
# DeepSeek LLM 配置（必需）
# ========================================
DEEPSEEK_API_KEY=sk-你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
TEMPERATURE=0.7
MAX_TOKENS=4096

# ========================================
# CAVEclient 配置
# ========================================
CAVE_DATASTACK=flywire_fafb_production

# ========================================
# 服务器配置
# ========================================
API_HOST=127.0.0.1
API_PORT=8000
FRONTEND_PORT=8501

# ========================================
# 日志配置
# ========================================
LOG_LEVEL=INFO
```

### 3.3 获取 DeepSeek API 密钥

1. 访问 https://platform.deepseek.com/
2. 注册/登录账户
3. 在控制台创建 API 密钥
4. 将密钥复制到 `.env` 文件的 `DEEPSEEK_API_KEY` 字段

---

## 第四步：获取 CAVEclient 令牌

CAVEclient 需要 Google 账户认证才能访问 FlyWire 果蝇连接组数据。

### 4.1 自动获取令牌（推荐）

```bash
python -c "from caveclient import CAVEclient; CAVEclient(datastack_name='flywire_fafb_production')"
```

运行后：

1. 浏览器会自动打开 Google 登录页面
2. 使用你的 Google 账户登录
3. 授权 CAVEclient 访问
4. 令牌会自动保存到 `~/.cloudvolume/secrets/cave-secret.json`

### 4.2 验证令牌

```bash
python -c "
from caveclient import CAVEclient
client = CAVEclient('flywire_fafb_production')
print(f'✓ CAVEclient 连接成功')
print(f'  数据栈: {client.datastack_name}')
"
```

---

## 第五步：启动系统

### 5.1 方式一：使用启动脚本（推荐新手）

**Windows:**

```bash
start.bat
```

**Linux/Mac:**

```bash
bash start.sh
```

### 5.2 方式二：手动分别启动（推荐开发者）

**终端 1 - 启动 API 服务器：**

```bash
python main.py api
```

看到以下输出表示成功：

```
INFO:     Started server process [xxxxx]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000
```

**终端 2 - 启动 Streamlit UI：**

```bash
python main.py ui
```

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
