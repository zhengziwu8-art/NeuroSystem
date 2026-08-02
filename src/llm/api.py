"""
[🔴 核心] FastAPI 后端网关 — 所有 HTTP 请求的入口
重要性: ⭐⭐⭐ (服务入口)
调用方: main.py (api 子命令 → uvicorn)
调用链: main.py → api.py → Coordinator → [各 Agent] → LLMClient + Visualization3DService
 功能: 提供 REST API：/query /chat /reindex /visualize/* /session/*
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
import uuid
import os
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor

from ..schemas.models import (
    Brian2SimulationRequest,
    FlyWireVisualizationRequest,
    QueryRequest,
    QueryResponse,
    TaskType,
)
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

# ---------- 线程池（避免同步调用阻塞事件循环）----------
_executor = ThreadPoolExecutor(max_workers=4)

# ---------- 核心服务（延迟初始化）----------
sessions: dict = {}

def _get_coordinator():
    """延迟初始化 Coordinator（避免启动时加载所有 Agent 依赖）"""
    if not hasattr(app.state, "coordinator"):
        from ..agents.coordinator import Coordinator
        app.state.coordinator = Coordinator()
    return app.state.coordinator

def _get_viz_service():
    """延迟初始化 Visualization3DService（避免启动时加载 plotly/trimesh）"""
    if not hasattr(app.state, "viz_service"):
        from ..services.visualization_3d import get_visualization_service
        app.state.viz_service = get_visualization_service()
    return app.state.viz_service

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
        "services": _get_coordinator().get_agent_status()
    }

# ---------- 查询处理 ----------
@app.post("/query")
async def process_query(request: QueryRequest):
    try:
        query = request.query
        session_id = request.session_id or str(uuid.uuid4())
        logger.info(f"新查询 - Session: {session_id}, Query: {query[:50]}")

        # 在线程池中运行同步 Coordinator，避免阻塞事件循环
        loop = asyncio.get_event_loop()

        def _run():
            return _get_coordinator().process_query(
                query=query,
                session_id=session_id,
                context=request.context,
                source=request.source,
                mysql_table=request.mysql_table,
                mode=request.mode,
            )

        if settings.ALLOW_TIMEOUT:
            # 有限超时模式
            result = await asyncio.wait_for(
                loop.run_in_executor(_executor, _run),
                timeout=settings.API_QUERY_TIMEOUT,
            )
        else:
            # 无限等待模式（超时已禁用）
            result = await loop.run_in_executor(_executor, _run)

        sessions[session_id] = result

        raw_task_type = result.get("task_type", "general")
        try:
            task_type = TaskType(raw_task_type)
        except ValueError:
            task_type = TaskType.GENERAL

        response_metadata = dict(result.get("metadata") or {})
        response_metadata.update({
            "session_id": session_id,
            "status": result.get("status", "success"),
            "agent_used": result.get("agent_used"),
        })

        return QueryResponse(
            response=result.get("response", result.get("message", "")),
            task_type=task_type,
            data=result.get("data"),
            metadata=response_metadata
        )
    except asyncio.TimeoutError:
        logger.warning(f"查询超时 - Session: {session_id}")
        return QueryResponse(
            response=f"查询超时（{settings.API_QUERY_TIMEOUT}秒），请尝试简化查询或关闭超时限制",
            task_type=TaskType.GENERAL,
            data=None,
            metadata={"session_id": session_id}
        )
    except Exception as e:
        logger.error(f"查询处理异常: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------- 流式查询（SSE）----------
@app.post("/query/stream")
async def process_query_stream(request: QueryRequest):
    """流式查询 — 通过 SSE 逐 token 返回 LLM 生成结果"""
    query = request.query
    session_id = request.session_id or str(uuid.uuid4())
    logger.info(f"流式查询 - Session: {session_id}, Query: {query[:50]}")

    async def event_generator():
        try:
            # 首帧：session 信息
            yield f"data: {json.dumps({'type': 'meta', 'session_id': session_id})}\n\n"
            loop = asyncio.get_running_loop()
            progress_events: asyncio.Queue = asyncio.Queue()

            def _report_progress(stage: str, message: str) -> None:
                loop.call_soon_threadsafe(
                    progress_events.put_nowait,
                    {"type": "progress", "stage": stage, "content": message},
                )

            def _run():
                return _get_coordinator().process_query(
                    query=query,
                    session_id=session_id,
                    context=request.context,
                    source=request.source,
                    mysql_table=request.mysql_table,
                    mode=request.mode,
                    progress_callback=_report_progress,
                )

            result_future = loop.run_in_executor(_executor, _run)
            while not result_future.done():
                try:
                    event = await asyncio.wait_for(progress_events.get(), timeout=0.1)
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    continue
            while not progress_events.empty():
                event = progress_events.get_nowait()
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            result = await result_future
            sessions[session_id] = result
            accumulated = result.get("response", result.get("message", ""))

            # Stream the coordinated final answer instead of bypassing tools.
            chunk_size = 24
            for idx in range(0, len(accumulated), chunk_size):
                token = accumulated[idx:idx + chunk_size]
                yield f"data: {json.dumps({'type': 'token', 'content': token}, ensure_ascii=False)}\n\n"

            # 结束帧
            yield f"data: {json.dumps({'type': 'done', 'full_content': accumulated, 'task_type': result.get('task_type', 'general'), 'status': result.get('status', 'success'), 'data': result.get('data'), 'metadata': result.get('metadata')}, ensure_ascii=False, default=str)}\n\n"

        except Exception as e:
            logger.error(f"流式查询异常: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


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

# ---------- 仿真结果图片服务 ----------
@app.get("/simulation/image/{filename}")
async def simulation_image(filename: str):
    """提供仿真结果图片（simulation_result.png 等）"""
    from pathlib import Path
    img_path = Path(settings.OUTPUT_DIR) / filename
    if img_path.exists():
        return FileResponse(str(img_path), media_type="image/png")
    raise HTTPException(status_code=404, detail="仿真结果图片不存在")


@app.post("/simulation/run")
async def run_brian2_simulation(request: Brian2SimulationRequest):
    """Run Brian2 only after every scientific choice has been supplied."""
    from ..services.brian2_simulation_service import get_brian2_simulation_service

    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(
            _executor,
            lambda: get_brian2_simulation_service().run(request.model_dump()),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("Brian2 simulation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


# ---------- 3D 可视化端点 ----------
@app.post("/visualize/flywire")
async def visualize_flywire(request: FlyWireVisualizationRequest):
    """Unified real-data FlyWire rendering endpoint (fafbseg + Navis)."""
    logger.info(
        "FlyWire render request: roots=%s mode=%s dataset=%s materialization=%s",
        request.root_ids,
        request.mode.value,
        request.dataset,
        request.materialization,
    )
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        _executor,
        lambda: _get_viz_service().visualize(
            request.root_ids,
            mode=request.mode.value,
            dataset=request.dataset,
            materialization=request.materialization,
            lod=request.lod,
            mirror=request.mirror,
            include_brain=request.include_brain,
            neuropils=request.neuropils,
            export_html=request.export_html,
            export_png=request.export_png,
        ),
    )
    if result.get("status") != "success":
        raise HTTPException(status_code=502, detail=result)
    artifact_urls: Dict[str, str] = {}
    if result.get("html_path"):
        artifact_urls["html"] = f"/visualize/artifact/{os.path.basename(result['html_path'])}"
    if result.get("png_path"):
        artifact_urls["png"] = f"/visualize/artifact/{os.path.basename(result['png_path'])}"
    result["artifact_urls"] = artifact_urls
    return result


@app.get("/visualize/artifact/{filename}")
async def visualization_artifact(filename: str):
    """Serve a generated HTML or PNG visualization artifact."""
    from pathlib import Path

    artifact = Path("data/visualizations") / Path(filename).name
    if not artifact.is_file():
        raise HTTPException(status_code=404, detail="可视化文件不存在")
    media_type = "text/html" if artifact.suffix.lower() == ".html" else "image/png"
    return FileResponse(str(artifact), media_type=media_type, filename=artifact.name)


@app.get("/visualize/neuron/{neuron_id}")
async def visualize_neuron(neuron_id: int, color: str = Query("blue")):
    try:
        logger.info(f"请求神经元3D可视化: {neuron_id}")
        result = _get_viz_service().visualize_neuron_mesh(neuron_id=neuron_id, color=color)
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
        result = _get_viz_service().visualize_neuron_with_synapses(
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
        result = _get_viz_service().visualize_neural_circuit(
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
        result = _get_viz_service().create_skeleton_visualization(neuron_id=neuron_id)
        if result.get("status") == "success":
            html_path = result.get("html_path")
            if html_path and os.path.exists(html_path):
                return FileResponse(html_path, media_type="text/html",
                                    filename=f"neuron_{neuron_id}_skeleton_3d.html")
        return result
    except Exception as e:
        logger.error(f"骨架可视化失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ---------- 新增：增强 3D 连接可视化端点 ----------
@app.get("/visualize/connectivity/{neuron_id}")
async def visualize_connectivity(
    neuron_id: int,
    mode: str = Query("auto"),
    max_nodes: int = Query(200),
):
    """增强 3D 连接可视化（真实 CAVE 坐标 + MySQL 连接）
    mode: auto / enhanced / webgl / demo
    """
    try:
        logger.info(f"请求增强 3D 连接可视化: neuron={neuron_id}, mode={mode}")
        from ..services.visualization_3d import visualize_neuron_3d_best
        result = visualize_neuron_3d_best(neuron_id, mode=mode, max_nodes=max_nodes)
        if result.get("status") == "success":
            html_path = result.get("html_path")
            if html_path and os.path.exists(html_path):
                return FileResponse(html_path, media_type="text/html",
                                    filename=f"connectivity_{neuron_id}_3d.html")
        return result
    except Exception as e:
        logger.error(f"增强 3D 可视化失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------- 新增：重建索引端点 ----------
@app.post("/reindex")
async def reindex(rebuild_code: bool = True, rebuild_db: bool = False):
    """重建代码索引和/或数据库元数据索引"""
    try:
        results = {}
        if rebuild_code:
            from ..retrieval.retriever import CodeRetriever
            from pathlib import Path
            retriever = CodeRetriever(project_root=Path.cwd())
            retriever.ensure_indexed(force_rebuild=True)
            results["code_index"] = f"重建完成，共 {retriever.chunk_count} 个代码块"

        if rebuild_db:
            from ..retrieval.mysql_schema import MySQLSchemaIndexer
            indexer = MySQLSchemaIndexer(
                host=settings.DB_HOST, port=settings.DB_PORT,
                user=settings.DB_USER, password=settings.DB_PASSWORD,
                database=settings.DB_NAME,
            )
            indexer.ensure_indexed(force_rebuild=True)
            results["db_schema_index"] = "重建完成"

        return {"status": "success", "results": results}
    except Exception as e:
        logger.error(f"重建索引失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ---------- 新增：聊天 Pydantic 模型 ----------
class _ChatRequest(BaseModel):
    query: str
    session_id: Optional[str] = None

class _ChatResponse(BaseModel):
    response: str
    session_id: str
    agent_used: str

# ---------- 新增：多轮聊天端点（带 RAG） ----------
@app.post("/chat", response_model=_ChatResponse)
async def chat_endpoint(request: _ChatRequest):
    """多轮聊天，自动使用 RAG 上下文构建"""
    try:
        session_id = request.session_id or str(uuid.uuid4())
        result = _get_coordinator().process_query(
            query=request.query,
            session_id=session_id,
        )
        sessions[session_id] = result
        return _ChatResponse(
            response=result.get("response", ""),
            session_id=session_id,
            agent_used=result.get("agent_used", "unknown"),
        )
    except Exception as e:
        logger.error(f"聊天处理失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ---------- 设置管理端点 ----------
_SETTINGS_WHITELIST = {
    "API_QUERY_TIMEOUT": int,
    "COORDINATOR_MAX_RETRIES": int,
    "CAVE_QUERY_LIMIT": int,
    "SQL_MAX_ROWS": int,
    "DB_SCHEMA_CACHE_TTL": int,
    "TEMPERATURE": float,
    "ALLOW_TIMEOUT": bool,
    "CHART_LANGUAGE": str,
}

@app.get("/settings")
async def get_settings():
    """返回 UI 可配置的设置项"""
    return {
        "settings": {
            k: getattr(settings, k)
            for k in _SETTINGS_WHITELIST
        }
    }

class _SettingsUpdate(BaseModel):
    updates: Dict[str, Any]

@app.post("/settings")
async def update_settings(request: _SettingsUpdate):
    """更新可配置的设置项（写入 .env 并重载配置）"""
    updated = []
    for key, value in request.updates.items():
        if key in _SETTINGS_WHITELIST:
            try:
                expected_type = _SETTINGS_WHITELIST[key]
                typed_value = expected_type(value)
                setattr(settings, key, typed_value)
                updated.append(key)
            except (ValueError, TypeError) as e:
                raise HTTPException(status_code=400, detail=f"设置 {key} 值无效: {e}")
        else:
            raise HTTPException(status_code=400, detail=f"不允许修改设置 {key}")
    return {"status": "success", "updated": updated}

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
