"""
[⚪ 遗留] LangChain 工具定义（未接线，保留参考）
重要性: ⭐ (遗留代码，未被任何活跃模块调用)
调用方: 无
说明: 定义了 6 个 LangChain 工具，但从未注册到 AgentExecutor，功能已被 FlyWireAgent 覆盖
"""
from typing import Dict, List, Optional, Any, Type
from pydantic import BaseModel, Field
from langchain.tools import BaseTool, tool
import json

from ..services.flywire_service import get_flywire_service
from ..services.parameter_mapping import get_parameter_mapper
from ..services.code_generator import get_code_generator
from ..utils.logger import logger


# ==================== 输入模型定义 ====================

class DownstreamQueryInput(BaseModel):
    """下游连接查询输入"""
    root_id: int = Field(description="神经元 Root ID，例如 720575940621039145")
    threshold: int = Field(default=5, description="突触数量阈值，低于此值的连接将被过滤（默认为 5）")


class UpstreamQueryInput(BaseModel):
    """上游连接查询输入"""
    root_id: int = Field(description="神经元 Root ID")
    threshold: int = Field(default=5, description="突触数量阈值")


class NeuronLocationInput(BaseModel):
    """神经元位置查询输入"""
    root_id: int = Field(description="神经元 Root ID")


class CircuitSimulationInput(BaseModel):
    """电路仿真输入"""
    root_id: int = Field(description="起始神经元 Root ID")
    threshold: int = Field(default=5, description="突触数量阈值")
    duration: int = Field(default=100, description="仿真时长（毫秒）")
    direction: str = Field(default="downstream", description="连接方向：'downstream' 或 'upstream'")


class NeuroglancerLinkInput(BaseModel):
    """Neuroglancer 链接生成输入"""
    neuron_ids: List[int] = Field(description="要可视化的神经元 ID 列表")


# ==================== LangChain 工具类 ====================

class DownstreamPartnersTool(BaseTool):
    """查询神经元下游连接的工具
    
    此工具用于查询给定果蝇神经元 ID 的下游连接情况。
    它会返回所有突触后神经元及其突触数量，并过滤掉弱连接。
    """
    name: str = "query_downstream_partners"
    description: str = """查询神经元的下游连接（突触后伙伴）。
    
    输入参数：
    - root_id: 神经元的 Root ID（必需）
    - threshold: 突触数量阈值，用于过滤弱连接（默认 5）
    
    返回：下游神经元列表，包含每个连接的突触数量。
    
    使用场景：当用户询问某个神经元连接到哪些神经元，或想要分析神经回路时使用。
    """
    args_schema: Type[BaseModel] = DownstreamQueryInput
    
    def _run(self, root_id: int, threshold: int = 5) -> str:
        """执行下游查询"""
        try:
            service = get_flywire_service()
            connections = service.get_downstream_partners(root_id, threshold)
            
            if not connections:
                return json.dumps({
                    "status": "success",
                    "message": f"神经元 {root_id} 没有找到满足阈值（>={threshold}）的下游连接",
                    "connections": []
                }, ensure_ascii=False)
            
            result = {
                "status": "success",
                "source_neuron": root_id,
                "threshold": threshold,
                "connection_count": len(connections),
                "total_synapses": sum(c.synapse_count for c in connections),
                "connections": [
                    {
                        "target_neuron": c.post_neuron_id,
                        "synapse_count": c.synapse_count,
                        "avg_size": c.avg_size
                    }
                    for c in connections[:20]  # 限制返回数量
                ]
            }
            
            if len(connections) > 20:
                result["note"] = f"显示前 20 个连接，共 {len(connections)} 个"
            
            return json.dumps(result, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error(f"下游查询失败: {e}")
            return json.dumps({
                "status": "error",
                "message": str(e)
            }, ensure_ascii=False)
    
    async def _arun(self, root_id: int, threshold: int = 5) -> str:
        """异步执行"""
        return self._run(root_id, threshold)


class UpstreamPartnersTool(BaseTool):
    """查询神经元上游连接的工具"""
    name: str = "query_upstream_partners"
    description: str = """查询神经元的上游连接（突触前伙伴）。
    
    输入参数：
    - root_id: 神经元的 Root ID（必需）
    - threshold: 突触数量阈值（默认 5）
    
    返回：上游神经元列表及突触数量。
    """
    args_schema: Type[BaseModel] = UpstreamQueryInput
    
    def _run(self, root_id: int, threshold: int = 5) -> str:
        try:
            service = get_flywire_service()
            connections = service.get_upstream_partners(root_id, threshold)
            
            if not connections:
                return json.dumps({
                    "status": "success",
                    "message": f"神经元 {root_id} 没有找到满足阈值的上游连接",
                    "connections": []
                }, ensure_ascii=False)
            
            result = {
                "status": "success",
                "target_neuron": root_id,
                "threshold": threshold,
                "connection_count": len(connections),
                "connections": [
                    {
                        "source_neuron": c.pre_neuron_id,
                        "synapse_count": c.synapse_count
                    }
                    for c in connections[:20]
                ]
            }
            
            return json.dumps(result, ensure_ascii=False, indent=2)
            
        except Exception as e:
            return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)
    
    async def _arun(self, root_id: int, threshold: int = 5) -> str:
        return self._run(root_id, threshold)


class NeuronLocationTool(BaseTool):
    """获取神经元位置的工具"""
    name: str = "get_neuron_location"
    description: str = """获取神经元的 3D 空间坐标。
    
    输入参数：
    - root_id: 神经元 Root ID
    
    返回：神经元的 X, Y, Z 坐标（单位：纳米）及 Neuroglancer 查看链接。
    """
    args_schema: Type[BaseModel] = NeuronLocationInput
    
    def _run(self, root_id: int) -> str:
        try:
            service = get_flywire_service()
            location = service.get_neuron_location(root_id)
            
            if location is None:
                return json.dumps({
                    "status": "error",
                    "message": f"无法获取神经元 {root_id} 的位置信息"
                }, ensure_ascii=False)
            
            return json.dumps({
                "status": "success",
                "neuron_id": root_id,
                "location": {
                    "x": location.soma_x,
                    "y": location.soma_y,
                    "z": location.soma_z,
                    "unit": "nanometers"
                },
                "neuroglancer_url": location.neuroglancer_url
            }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)
    
    async def _arun(self, root_id: int) -> str:
        return self._run(root_id)


class GenerateSimulationTool(BaseTool):
    """生成 Brian2 仿真代码的工具"""
    name: str = "generate_simulation_code"
    description: str = """根据神经元连接数据生成 Brian2 仿真代码。
    
    此工具会：
    1. 查询指定神经元的连接数据
    2. 将突触数量映射为仿真权重参数
    3. 生成可运行的 Python 仿真脚本
    
    输入参数：
    - root_id: 起始神经元 Root ID
    - threshold: 突触阈值（默认 5）
    - duration: 仿真时长，毫秒（默认 100）
    - direction: 连接方向，'downstream' 或 'upstream'
    
    返回：生成的代码文件路径及仿真参数说明。
    """
    args_schema: Type[BaseModel] = CircuitSimulationInput
    
    def _run(
        self,
        root_id: int,
        threshold: int = 5,
        duration: int = 100,
        direction: str = "downstream"
    ) -> str:
        try:
            # 1. 获取电路数据
            service = get_flywire_service()
            circuit_data = service.get_circuit_data(
                root_id=root_id,
                direction=direction,
                threshold=threshold
            )
            
            if circuit_data["connection_count"] == 0:
                return json.dumps({
                    "status": "warning",
                    "message": f"神经元 {root_id} 没有找到满足条件的连接，无法生成仿真代码"
                }, ensure_ascii=False)
            
            # 2. 生成代码
            generator = get_code_generator()
            result = generator.generate_from_circuit_data(
                circuit_data=circuit_data,
                params={"duration": duration}
            )
            
            # 3. 获取参数映射摘要
            mapper = get_parameter_mapper()
            neuron_id_map = {nid: idx for idx, nid in enumerate(circuit_data["neurons"])}
            params = mapper.map_circuit(circuit_data["connections"], neuron_id_map)
            summary = mapper.get_weight_summary(params)
            
            return json.dumps({
                "status": "success",
                "message": "仿真代码生成成功",
                "file_path": result["file_path"],
                "source_neuron": root_id,
                "target_count": result["target_count"],
                "connection_count": result["connection_count"],
                "duration_ms": duration,
                "parameter_mapping": {
                    "method": "线性映射 + 饱和效应",
                    "formula": "weight = synapse_count × scaling_factor (with saturation)",
                    "summary": summary
                },
                "next_steps": [
                    f"运行代码: python {result['file_path']}",
                    "查看结果图: simulation_result_*.png",
                    "分析数据: simulation_result_*.json"
                ]
            }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error(f"代码生成失败: {e}")
            return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)
    
    async def _arun(self, **kwargs) -> str:
        return self._run(**kwargs)


class NeuroglancerLinkTool(BaseTool):
    """生成 Neuroglancer 可视化链接的工具"""
    name: str = "generate_neuroglancer_link"
    description: str = """生成 Neuroglancer 3D 可视化链接。
    
    FlyWire 的 Neuroglancer 提供专业的 3D 神经元可视化。
    此工具生成可直接在浏览器中打开的链接。
    
    输入参数：
    - neuron_ids: 要可视化的神经元 ID 列表
    
    返回：Neuroglancer 链接 URL
    """
    args_schema: Type[BaseModel] = NeuroglancerLinkInput
    
    def _run(self, neuron_ids: List[int]) -> str:
        try:
            # 生成 FlyWire Neuroglancer 链接
            base_url = "https://ngl.flywire.ai/"
            
            # 获取第一个神经元的位置作为视图中心
            service = get_flywire_service()
            location = service.get_neuron_location(neuron_ids[0]) if service.is_connected() else None
            
            # 构建 Neuroglancer 状态
            segments = [str(nid) for nid in neuron_ids]
            
            if location:
                position = f"[{location.soma_x:.0f},{location.soma_y:.0f},{location.soma_z:.0f}]"
            else:
                position = "[0,0,0]"
            
            # 简化的 URL 格式
            url = f"{base_url}#!{{'position':{position},'layers':[{{'type':'segmentation','source':'precomputed://gs://flywire_v141_m783','selectedAlpha':0.3,'segments':{segments}}}]}}"
            
            return json.dumps({
                "status": "success",
                "neuroglancer_url": url,
                "neuron_count": len(neuron_ids),
                "message": "点击链接在浏览器中查看 3D 可视化",
                "note": "建议使用 Chrome 浏览器获得最佳体验"
            }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)
    
    async def _arun(self, neuron_ids: List[int]) -> str:
        return self._run(neuron_ids)


# ==================== 工具注册 ====================

def get_all_tools() -> List[BaseTool]:
    """获取所有可用工具"""
    return [
        DownstreamPartnersTool(),
        UpstreamPartnersTool(),
        NeuronLocationTool(),
        GenerateSimulationTool(),
        NeuroglancerLinkTool(),
        LocalPathwayQueryTool()   # 新增这一行
    ]


def get_tool_descriptions() -> str:
    """获取工具描述摘要"""
    tools = get_all_tools()
    descriptions = []
    for tool in tools:
        descriptions.append(f"- {tool.name}: {tool.description.split(chr(10))[0]}")
    return "\n".join(descriptions)


# ==================== 本地 MySQL 查询工具（新增） ====================

class LocalPathwayQueryInput(BaseModel):
    """本地通路查询输入"""
    source_region: str = Field(description="起始脑区，例如 'AL'")
    target_region: str = Field(description="目标脑区，例如 'MB'")


class LocalPathwayQueryTool(BaseTool):
    """查询本地 MySQL 数据库中两个脑区之间的神经通路"""
    name: str = "query_local_pathways"
    description: str = """查询本地 MySQL 数据库中两个脑区之间的直接神经连接通路。

    输入参数：
    - source_region: 起始脑区（如 'AL'）
    - target_region: 目标脑区（如 'MB'）

    返回：连接记录，包含突触前后神经元ID、侧别、细胞类型、突触数量等。

    使用场景：当用户询问脑区间通路（例如“AL 到 MB 的连接”）时使用。
    """
    args_schema: Type[BaseModel] = LocalPathwayQueryInput

    def _run(self, source_region: str, target_region: str) -> str:
        try:
            import pymysql

            # 请修改为你的实际 MySQL 连接信息
            conn = pymysql.connect(
                host='localhost',
                user='root',
                password='root123',
                database='flywire',
                charset='utf8mb4'
            )
            cursor = conn.cursor()

            sql = """
                SELECT 
                    conn.pre_root_id,
                    pre_class.side AS pre_side,
                    pre_class.class AS pre_class,
                    conn.post_root_id,
                    post_class.side AS post_side,
                    post_class.class AS post_class,
                    conn.syn_count,
                    conn.nt_type,
                    conn.neuropil
                FROM connection conn
                JOIN classification pre_class ON conn.pre_root_id = pre_class.root_id
                JOIN classification post_class ON conn.post_root_id = post_class.root_id
                WHERE conn.neuropil LIKE %s 
                   OR conn.neuropil LIKE %s
                -- LIMIT 20
            """
            cursor.execute(sql, (f'%{source_region}%', f'%{target_region}%'))
            rows = cursor.fetchall()
            """
                     if not rows:
                return f"未找到从 {source_region} 到 {target_region} 的连接记录。"

            lines = [f"{source_region} → {target_region} 通路（{len(rows)}条）："]
            for row in rows:
                pre_id = row[0]
                pre_side = row[1] or "-"
                pre_class = row[2] or "-"
                post_id = row[3]
                post_side = row[4] or "-"
                post_class = row[5] or "-"
                syn = row[6]
                nt = row[7] or "-"
                neuropil = row[8] or "-"

                line = (f"{pre_id} → {post_id} | "
                        f"前侧: {pre_side} | 前类: {pre_class} | "
                        f"后侧: {post_side} | 后类: {post_class} | "
                        f"突触: {syn} | 递质: {nt} | 脑区: {neuropil}")
                lines.append(line)

            return "\n".join(lines)
            """
            conn.close()

            if not rows:
                return json.dumps({
                    "status": "success",
                    "message": f"未找到从 {source_region} 到 {target_region} 的直接连接记录。"
                }, ensure_ascii=False)

            # 格式化结果
            connections = []
            for row in rows:
                connections.append({
                    "pre_root_id": row[0],
                    "pre_side": row[1],
                    "pre_class": row[2],
                    "post_root_id": row[3],
                    "post_side": row[4],
                    "post_class": row[5],
                    "syn_count": row[6],
                    "nt_type": row[7],
                    "neuropil": row[8]
                })

            return json.dumps({
                "status": "success",
                "source_region": source_region,
                "target_region": target_region,
                "connection_count": len(connections),
                "connections": connections
            }, ensure_ascii=False, indent=2)


        except Exception as e:
            logger.error(f"本地数据库查询失败: {e}")
            return json.dumps({"status": "error", "message": str(e)}, ensure_ascii=False)

    async def _arun(self, source_region: str, target_region: str) -> str:
        return self._run(source_region, target_region)