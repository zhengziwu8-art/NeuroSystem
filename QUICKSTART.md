# 🚀 NeuroSystem 快速开始

> 📅 最后更新: 2026-08-11

5 分钟内从零启动，完成第一条神经科学查询。

---

## 1️⃣ 环境准备

```bash
# 使用 Python 3.12 项目虚拟环境（推荐）
python -m venv .venv
.venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 安装项目为可编辑包
pip install -e .
```

## 2️⃣ 配置密钥

```bash
copy .env.example .env
```

编辑 `.env`，填入必要密钥：

```env
DEEPSEEK_API_KEY=sk-你的密钥
DB_PASSWORD=你的MySQL密码
FLYWIRE_DATASET=public
FLYWIRE_MATERIALIZATION=latest
CAVE_ALLOW_MOCK_DATA=False
NEURO_DEBUG=False
```

## 3️⃣ 一键启动

```bash
python main.py
```

启动后自动：
1. ✅ 启动 API 后端（http://127.0.0.1:8000）
2. ✅ 打开 Streamlit 前端（http://localhost:8501）

按 `Ctrl+C` 同时关闭全部服务。

## 4️⃣ 测试查询

在聊天框输入以下问题，验证各链路：

| 测试内容 | 输入 | 数据源 |
|---------|------|--------|
| **NL2SQL** | `connection 表有多少条记录？` | MySQL |
| **NL2SQL** | `AL脑区有多少突触` | MySQL |
| **CAVE递质** | `AL脑区的神经递质分布` | CAVE |
| **CAVE分类** | `神经元分类统计` | CAVE |
| **真实 Mesh** | `展示神经元 720575940630479697 的真实 mesh 和全脑背景` | CAVE |
| **镜像骨架** | `镜像叠加神经元 720575940630479697 的骨架` | CAVE |

## 5️⃣ 子命令模式

```bash
python main.py api       # 仅后端
python main.py ui        # 仅前端
python main.py index     # 重建 ChromaDB 代码索引
python main.py db        # 检查 MySQL
```

## ❓ 常见问题

**Q: MySQL 连接失败？**
A: 确保 MySQL 服务已运行，`DB_PASSWORD` 配置正确（默认密码 `root123`）。

**Q: 提示 DeepSeek API 密钥未配置？**
A: 在 `.env` 中设置 `DEEPSEEK_API_KEY=sk-...`。

**Q: 查询响应慢或超时？**
A: DeepSeek API 生成复杂 SQL 可能需要 1-5 分钟。可通过 API 调整超时：
```
curl -X POST http://localhost:8000/settings -H "Content-Type: application/json" -d '{"updates":{"API_QUERY_TIMEOUT":600}}'
```

**Q: 旧表与新表有什么区别？**
A: `connection` 表（105 万行）部分神经元无名称关联；`connections_no_threshold`（2200 万行）100% 关联名称表，推荐使用新表。

**Q: 可视化为什么明确报错而不是显示演示神经元？**
A: 新实现禁止随机形态冒充 FlyWire 数据。请检查 `fafbseg/navis/flybrains` 是否安装、网络是否可访问，以及 root ID 是否为当前版本；运行 `set RUN_CAVE_LIVE=1 && pytest tests/integration/test_cave_live.py -v` 可定位具体功能。

## 📚 了解更多

- `README.md` — 完整项目文档
- `docs/cave_visualization.md` — CAVE/fafbseg/Navis 可视化与测试指南

看到以下输出表示启动成功：

```
Uvicorn running on http://127.0.0.1:8000
You can now view your Streamlit app at http://localhost:8501
```
