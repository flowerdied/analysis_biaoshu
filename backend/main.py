import logging
import os
from pathlib import Path
from dotenv import load_dotenv

# 从项目根 .env 加载配置；必须在 bidagent.config 读取环境变量之前执行
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api import analysis, self_audit as self_audit_api, sse as sse_api, dimensions, tasks as tasks_api, experience as experience_api, history, files, standards
from backend.services.task_store import TaskStore
from backend.services.sse_manager import SSEManager
from backend.services.pipeline_service import PipelineService
from bidagent.llm.client import OpenAICompatibleClient
from bidagent.config import MODEL_MAP, API_BASE, API_KEY, DB_PATH


def create_app(task_store=None, sse_manager=None):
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
    return app


app = create_app()
