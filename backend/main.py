import logging
import os
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from backend.api import analysis, self_audit as self_audit_api, sse as sse_api, dimensions, tasks as tasks_api, experience as experience_api, history, files, standards
from backend.services.task_store import TaskStore
from backend.services.sse_manager import SSEManager
from backend.services.pipeline_service import PipelineService
from bidagent.llm.client import OpenAICompatibleClient
from bidagent.config import MODEL_MAP, API_BASE, API_KEY, DB_PATH


def create_app(task_store=None, sse_manager=None, static_dir=None):
    app = FastAPI(title="标书分析系统", version="0.1.0")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    app.state.task_store = task_store or TaskStore(Path("output"))
    app.state.sse_manager = sse_manager or SSEManager()
    logger = logging.getLogger(__name__)
    llm = None
    if API_KEY:
        try:
            llm = OpenAICompatibleClient(MODEL_MAP, API_BASE, API_KEY)
        except Exception:
            logger.exception("LLM 客户端初始化失败，反馈提炼功能不可用")
    if llm is None:
        logger.warning("LLM 未配置，反馈提炼功能不可用。请设置 BIDAGENT_API_KEY 环境变量。")
    app.state.llm = llm
    app.state.pipeline_service = PipelineService(llm=llm, db_path=DB_PATH, sse_manager=app.state.sse_manager, task_store=app.state.task_store)
    app.include_router(analysis.router)
    app.include_router(self_audit_api.router)
    app.include_router(sse_api.router)
    app.include_router(dimensions.router)
    app.include_router(tasks_api.router)
    app.include_router(experience_api.router)
    app.include_router(history.router)
    app.include_router(files.router)
    app.include_router(standards.router)
    _mount_spa(app, dist=static_dir)
    return app


def _mount_spa(app, dist=None):
    """托管前端构建产物（frontend/dist）。dist 不存在或缺 index.html 则跳过（纯 API 模式）。

    - 真实静态文件（含 /assets/*）直接返回，带路径穿越防护（禁止逃逸出 dist）；
    - 其余非 /api 路径回退到 index.html，保证 react-router 前端路由刷新不 404；
    - /api/* 未匹配的路径返回 404，而非 index.html。
    此路由在所有 API router 之后注册，不会吞掉已注册的业务接口。
    """
    if dist is None:
        dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    dist = Path(dist).resolve()
    if not dist.is_dir():
        return
    index_html = dist / "index.html"
    if not index_html.is_file():
        return

    @app.get("/{full_path:path}")
    async def _spa_catch_all(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (dist / full_path).resolve()
        try:
            candidate.relative_to(dist)  # 拒绝穿越到 dist 之外
        except ValueError:
            raise HTTPException(status_code=404, detail="Not Found")
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(index_html))


app = create_app()
