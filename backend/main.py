import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api import dimensions
from backend.api import tasks as tasks_api
from backend.services.task_store import TaskStore
from backend.services.sse_manager import SSEManager


def create_app(task_store=None, sse_manager=None):
    app = FastAPI(title="标书分析系统", version="0.1.0")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    app.state.task_store = task_store or TaskStore(Path("output"))
    app.state.sse_manager = sse_manager or SSEManager()
    app.include_router(dimensions.router)
    app.include_router(tasks_api.router)
    return app


app = create_app()
