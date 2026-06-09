"""后端网关 - FastAPI 应用（精简版）"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from typing import List
import uuid
import os

from ..schemas.models import QueryRequest, QueryResponse, TaskType
from ..agents.coordinator import Coordinator
from ..services.visualization_3d import get_visualization_service
from ..utils.config import settings
from ..utils.logger import logger

# ---------- 初始化 FastAPI ----------
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="基于 LangChain 和 CAVEclient 的神经科学 LLM Agent"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- 核心服务 ----------
coordinator = Coordinator()
viz_service = get_visualization_service()
sessions = {}

# ---------- 基础端点 ----------
@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.VERSION,
        "status": "running"
    }

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "services": coordinator.get_agent_status()
    }

# ---------- 查询处理 ----------
@app.post("/query")
async def process_query(request: QueryRequest):
    try:
        query = request.query
        session_id = request.session_id or str(uuid.uuid4())
        logger.info(f"新查询 - Session: {session_id}, Query: {query[:50]}")

        result = coordinator.process_query(
            query=query,
            session_id=session_id,
            context=request.context
        )
        sessions[session_id] = result

        raw_task_type = result.get("task_type", "general")
        try:
            task_type = TaskType(raw_task_type)
        except ValueError:
            task_type = TaskType.GENERAL

        return QueryResponse(
            response=result.get("response", result.get("message", "")),
            task_type=task_type,
            data=result.get("data"),
            metadata={"session_id": session_id}
        )
    except Exception as e:
        logger.error(f"查询处理异常: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ---------- 会话管理 ----------
@app.get("/session/{session_id}")
async def get_session(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    return sessions[session_id]

@app.get("/sessions")
async def list_sessions(limit: int = Query(10, ge=1, le=100)):
    session_list = list(sessions.values())[-limit:]
    return {"count": len(session_list), "sessions": session_list}

@app.delete("/session/{session_id}")
async def delete_session(session_id: str):
    if session_id in sessions:
        del sessions[session_id]
        return {"status": "deleted", "session_id": session_id}
    raise HTTPException(status_code=404, detail="会话不存在")

@app.get("/clear")
async def clear_all():
    global sessions
    count = len(sessions)
    sessions = {}
    return {"status": "cleared", "count": count}

# ---------- 3D 可视化端点 ----------
@app.get("/visualize/neuron/{neuron_id}")
async def visualize_neuron(neuron_id: int, color: str = Query("blue")):
    try:
        logger.info(f"请求神经元3D可视化: {neuron_id}")
        result = viz_service.visualize_neuron_mesh(neuron_id=neuron_id, color=color)
        if result.get("status") == "success":
            html_path = result.get("html_path")
            if html_path and os.path.exists(html_path):
                return FileResponse(html_path, media_type="text/html",
                                    filename=f"neuron_{neuron_id}_3d.html")
        return result
    except Exception as e:
        logger.error(f"神经元可视化失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/visualize/neuron/{neuron_id}/synapses")
async def visualize_neuron_with_synapses(
    neuron_id: int,
    show_pre: bool = Query(True),
    show_post: bool = Query(True)
):
    try:
        logger.info(f"请求神经元突触3D可视化: {neuron_id}")
        result = viz_service.visualize_neuron_with_synapses(
            neuron_id=neuron_id,
            show_pre_synapses=show_pre,
            show_post_synapses=show_post
        )
        if result.get("status") == "success":
            html_path = result.get("html_path")
            if html_path and os.path.exists(html_path):
                return FileResponse(html_path, media_type="text/html",
                                    filename=f"neuron_{neuron_id}_synapses_3d.html")
        return result
    except Exception as e:
        logger.error(f"突触可视化失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/visualize/circuit")
async def visualize_circuit(
    neuron_ids: List[int],
    show_connections: bool = Query(True)
):
    try:
        logger.info(f"请求神经电路3D可视化: {neuron_ids}")
        result = viz_service.visualize_neural_circuit(
            neuron_ids=neuron_ids,
            show_connections=show_connections
        )
        if result.get("status") == "success":
            html_path = result.get("html_path")
            if html_path and os.path.exists(html_path):
                return FileResponse(html_path, media_type="text/html",
                                    filename="neural_circuit_3d.html")
        return result
    except Exception as e:
        logger.error(f"电路可视化失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/visualize/skeleton/{neuron_id}")
async def visualize_skeleton(neuron_id: int):
    try:
        logger.info(f"请求神经元骨架3D可视化: {neuron_id}")
        result = viz_service.create_skeleton_visualization(neuron_id=neuron_id)
        if result.get("status") == "success":
            html_path = result.get("html_path")
            if html_path and os.path.exists(html_path):
                return FileResponse(html_path, media_type="text/html",
                                    filename=f"neuron_{neuron_id}_skeleton_3d.html")
        return result
    except Exception as e:
        logger.error(f"骨架可视化失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ---------- 启动入口 ----------
if __name__ == "__main__":
    import uvicorn
    logger.info(f"启动 API 服务器 {settings.API_HOST}:{settings.API_PORT}")
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        log_level=settings.LOG_LEVEL.lower()
    )