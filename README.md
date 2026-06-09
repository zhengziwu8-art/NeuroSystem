# 🧠 神经科学 LLM Agent 系统

基于 **DeepSeek LLM**、**CAVEclient** 和 **Brian2** 的神经科学 AI 代理系统。

## ✨ 功能特性

- 🔍 **连接组查询** - 查询 FlyWire 数据库中的神经元连接
- 🧪 **仿真代码生成** - 自动生成 Brian2 神经仿真脚本
- 🌐 **3D 可视化** - Neuroglancer 链接 + 本地 3D 渲染
- 💬 **自然语言交互** - 通过对话完成复杂任务

## 🏗️ 系统架构

```
用户界面 (Streamlit)
       ↓
   API 网关 (FastAPI)
       ↓
   Agent 协调器 (NeuroscienceAgent)
       ↓
┌──────────────────────────────────────────┐
│  服务层                                   │
├──────────────────────────────────────────┤
│ • FlyWireService     - 连接组数据查询     │
│ • ParameterMapper    - 参数映射           │
│ • Brian2CodeGenerator - 代码生成          │
│ • Visualization3D    - 3D 可视化          │
└──────────────────────────────────────────┘
       ↓
┌──────────────────────────────────────────┐
│  数据层                                   │
├──────────────────────────────────────────┤
│ • SQLite            - 会话/缓存/标注      │
│ • ChromaDB          - 向量知识库          │
│ • CAVE 云端数据库    - FlyWire 连接组      │
└──────────────────────────────────────────┘
```

## 🚀 快速开始

### 1. 初始化项目

```bash
# 激活环境
conda activate Neurosystem

# 初始化系统
python init.py
```

### 2. 启动服务

```bash
# 方式一：使用启动脚本
start.bat

# 方式二：分别启动
python main.py api   # 终端1：启动 API 服务
python main.py ui    # 终端2：启动 Web UI
```

### 3. 访问系统

- **Web UI**: http://localhost:8501
- **API 文档**: http://localhost:8000/docs

## 📁 项目结构

```
NeuroSystem/
├── main.py              # 入口文件
├── init.py              # 初始化脚本
├── requirements.txt     # 依赖列表
├── .env                 # 环境配置
├── src/
│   ├── agents/          # Agent 实现
│   ├── llm/             # LLM 客户端和 API
│   ├── services/        # 业务服务
│   ├── database/        # 数据库管理
│   ├── knowledge/       # 向量知识库
│   ├── schemas/         # 数据模型
│   └── utils/           # 工具函数
├── ui/
│   └── app.py           # Streamlit UI
├── data/                # 数据目录
│   ├── chroma/          # 向量数据库
│   ├── output/          # 输出文件
│   └── visualizations/  # 3D 可视化
└── templates/           # Brian2 模板
```

## 💬 使用示例

### 连接查询
```
查询神经元 720575940621039145 的下游连接
```

### 仿真生成
```
为神经元 720575940621039145 生成 Brian2 仿真代码
```

### 分析
```
分析神经元 720575940621039145 的连接特性
```

### 可视化
```
给我神经元 720575940621039145 的 Neuroglancer 链接
```

## ⚙️ 配置说明

编辑 `.env` 文件：

```env
# DeepSeek API (必需)
DEEPSEEK_API_KEY=your-api-key
DEEPSEEK_BASE_URL=https://api.deepseek.com

# LLM 配置
LLM_MODEL=deepseek-chat
TEMPERATURE=0.7

# 服务配置
API_HOST=127.0.0.1
API_PORT=8000

# CAVE 配置 (可选)
CAVE_DATASTACK=flywire_fafb_production
```

## 📦 依赖安装

```bash
pip install -r requirements.txt
```

核心依赖：
- `openai` - LLM API
- `fastapi` + `uvicorn` - API 服务
- `streamlit` - Web UI
- `plotly` - 3D 可视化

可选依赖：
- `caveclient` - FlyWire 数据查询
- `brian2` - 神经仿真
- `chromadb` - 向量数据库

## 🔧 API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/query` | POST | 主查询接口 |
| `/health` | GET | 健康检查 |
| `/visualize/neuron/{id}` | GET | 神经元 3D |
| `/visualize/skeleton/{id}` | GET | 骨架可视化 |

## 📄 许可证

MIT License
```mermaid
graph TD
    User[🧑‍🔬 神经科学家] --> UI[前端交互层<br/>Streamlit UI]
    UI --> API[后端网关<br/>FastAPI]
    
    subgraph Core["核心智能编排层"]
        API --> Agent[NeuroscienceAgent<br/>意图解析 + 任务路由]
        Agent --> LLM[DeepSeek LLM<br/>LangChain 集成]
        Agent --> Memory[记忆管理<br/>短期 + 长期记忆]
    end
    
    subgraph Tools["LangChain 工具层"]
        LLM -- 工具调用 --> T1[downstream_partners<br/>查询下游连接]
        LLM -- 工具调用 --> T2[upstream_partners<br/>查询上游连接]
        LLM -- 工具调用 --> T3[neuron_location<br/>获取3D坐标]
        LLM -- 工具调用 --> T4[generate_simulation<br/>生成Brian2代码]
        LLM -- 工具调用 --> T5[neuroglancer_link<br/>生成可视化链接]
    end
    
    subgraph Services["业务服务层"]
        T1 --> FlyWire[FlyWireService<br/>CAVEclient 封装]
        T2 --> FlyWire
        T3 --> FlyWire
        T4 --> CodeGen[Brian2CodeGenerator<br/>Jinja2 模板渲染]
        T5 --> FlyWire
        CodeGen --> Mapper[ParameterMapper<br/>突触→权重映射]
    end
    
    subgraph Data["基础设施与数据层"]
        FlyWire --> CAVE[(CAVE 数据库<br/>FlyWire 连接组)]
        Mapper --> Formula[生物物理参数<br/>映射公式库]
        CodeGen --> Template[Brian2 模板<br/>LIF 神经元模型]
        Memory --> VectorDB[(ChromaDB<br/>向量知识库)]
    end
    
    subgraph Output["输出结果"]
        Agent --> R1[📊 连接分析报告]
        Agent --> R2[📄 Brian2 仿真代码]
        Agent --> R3[🔗 Neuroglancer 链接]
    end
    
    %% 样式定义
    classDef primary fill:#4CAF50,stroke:#333,stroke-width:2px,color:white
    classDef secondary fill:#2196F3,stroke:#333,stroke-width:2px,color:white
    classDef tool fill:#FF9800,stroke:#333,stroke-width:1px
    classDef data fill:#9C27B0,stroke:#333,stroke-width:1px,color:white
    
    class Agent,LLM primary
    class FlyWire,CodeGen,Mapper secondary
    class T1,T2,T3,T4,T5 tool
    class CAVE,VectorDB,Formula,Template data
```