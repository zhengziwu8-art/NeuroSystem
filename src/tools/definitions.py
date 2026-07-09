"""
[🔴 核心] Function Calling 工具定义 — OpenAI 格式
重要性: ⭐⭐⭐ (意图路由的核心)
调用方: Coordinator (src/agents/coordinator.py)
功能: 定义了所有可被 LLM 调用的工具（函数）及其参数 JSON Schema
"""
from typing import List, Dict


def get_tool_definitions() -> List[Dict]:
    """返回所有可用的 Function Calling 工具定义列表。"""
    return [
        {
            "type": "function",
            "function": {
                "name": "nl2sql",
                "description": "将自然语言转换为 MySQL SQL 查询语句，在本地 flywire 数据库执行。\n"
                               "适用：简单计数、筛选(DISTINCT/WHERE)、统计(COUNT/GROUP BY)等单表或简单 JOIN。\n"
                               "也支持跨脑区通路查询（如'AL到MB的通路数'），使用 connections_no_threshold 表 JOIN names 实现。\n"
                               "⚠️ 如果用户选择的是 CAVE 模式，跨脑区查询必须用 cave_query。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "用户的自然语言查询内容，按原样传入"
                        }
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "flywire_query",
                "description": "通过 FlyWire API 查询神经元的上下游连接、获取位置信息或生成 Neuroglancer 可视化链接。"
                               "适用于需要从 CAVE 数据服务获取实时连接组数据的场景。"
                               "注意：如果只是查数据库中的数据（如 connection 表），请用 nl2sql 工具，不要用这个。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["downstream", "upstream", "neuroglancer", "info"],
                            "description": "操作类型：downstream=下游连接, upstream=上游连接, neuroglancer=生成链接, info=基本信息"
                        },
                        "neuron_id": {
                            "type": "integer",
                            "description": "神经元的 root ID，通常是 15 位以上的数字"
                        }
                    },
                    "required": ["action", "neuron_id"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "run_simulation",
                "description": "为指定神经元生成 Brian2 仿真代码并执行。"
                               "用户问题中包含'仿真'、'模拟'、'运行'等关键词时使用。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "neuron_id": {
                            "type": "integer",
                            "description": "神经元的 root ID"
                        }
                    },
                    "required": ["neuron_id"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "analyze_architecture",
                "description": "对项目代码进行架构分析，生成模块依赖图、类清单、函数清单，并检测循环依赖。"
                               "当用户询问项目结构、依赖关系、代码分析、类图等问题时使用。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "task": {
                            "type": "string",
                            "description": "分析请求，原样传入即可"
                        }
                    },
                    "required": ["task"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "cave_query",
                "description": "【脑区通路专用】通过 FlyWire CAVE API 实时查询跨脑区通路和脑区分布。\n"
                               "'XX到XX脑区的通路/通路数/连接有多少'这类问题必须用此工具。\n"
                               "也用于脑区分布查询、neuropil 统计（如'AL脑区有多少突触'）。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "用户的自然语言查询内容"
                        }
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "visualize_neuron",
                "description": "生成指定神经元的 3D 形态可视化 HTML 页面。\n"
                               "当用户要求'展示神经元结构'、'3D 可视化'、'查看神经元形态'等时使用此工具。\n"
                               "注意：该工具使用 Plotly 生成 3D 模型，在 public 数据栈上为模拟形态。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "neuron_id": {
                            "type": "integer",
                            "description": "神经元的 root ID，通常是 15 位以上的数字"
                        },
                        "color": {
                            "type": "string",
                            "description": "显示颜色，如 'blue', 'red', 'green' 等",
                            "default": "blue"
                        }
                    },
                    "required": ["neuron_id"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "chat",
                "description": "通用聊天工具，用于回答神经科学知识问答、概念解释、一般性问题等。"
                               "当用户的问题不涉及数据库查询、FlyWire 连接组、仿真或架构分析时使用此工具。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "message": {
                            "type": "string",
                            "description": "用户的消息内容"
                        }
                    },
                    "required": ["message"]
                }
            }
        }
    ]
