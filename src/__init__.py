"""
[🔴 核心] NeuroSystem 神经科学 LLM Agent 系统
重要性: ⭐⭐⭐ (包根)

核心模块:
- agents:      Agent 实现（Coordinator + 4 个 Agent）
- analysis:    AST 代码分块 + 架构分析（来自 step5）
- retrieval:   三源检索（代码/数据库/记忆，来自 step5）
- llm:         LLM 客户端 + API 网关 + Prompt 构建
- services:    业务服务（FlyWire/代码生成/3D 可视化）
- schemas:     Pydantic 数据模型
- tools:       工具函数（db_schema + 遗留 langchain_tools）
- utils:       配置 + 日志
- database:    遗留 SQLite 管理
- knowledge:   遗留知识库
- memory:      遗留记忆管理
"""

__version__ = "1.0.0"
__author__ = "NeuroSystem Team"
