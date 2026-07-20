"""
[🔴 核心] NeuroSystem 神经科学 LLM Agent 系统
重要性: ⭐⭐⭐ (包根)

核心模块:
- agents:      Agent 实现（Coordinator + 4 个 Agent）
- analysis:    AST 代码分块（供 CodeRetriever RAG 检索使用）
- retrieval:   三源检索（代码/数据库/记忆，来自 step5）
- llm:         LLM 客户端 + API 网关 + Prompt 构建
- services:    业务服务（FlyWire/代码生成/3D 可视化/仿真）
- schemas:     Pydantic 数据模型
- tools:       FC 工具定义 + 数据库结构获取
- utils:       配置 + 日志 + 重试工具
"""

__version__ = "1.0.0"
__author__ = "NeuroSystem Team"
