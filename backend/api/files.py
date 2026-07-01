"""源文件服务:让前端可通过 /api/files/{task_id}/source 访问原始标书文件。"""
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import FileResponse
import os

router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("/{task_id}/source")
async def serve_source(task_id: str, request: Request):
    task = request.app.state.task_store.get_task(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    source_dir = getattr(task, "source_dir", "") or ""
    if not source_dir or not os.path.isdir(source_dir):
        raise HTTPException(404, "源文件未找到")

    # 返回目录中的第一个文件作为源文件
    files = [f for f in os.listdir(source_dir) if os.path.isfile(os.path.join(source_dir, f))]
    if not files:
        raise HTTPException(404, "源文件未找到")

    source_path = os.path.join(source_dir, files[0])
    return FileResponse(source_path, media_type="application/octet-stream")
