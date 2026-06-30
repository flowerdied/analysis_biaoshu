"""自资质审验 API:嵌套在分析任务下,只接受企业文件,复用已有标书报告。"""
import json
import asyncio
import shutil
import tempfile
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Request, BackgroundTasks, HTTPException
from sse_starlette.sse import EventSourceResponse
from backend.schemas import SelfAuditTaskInfo
from backend.services.pipeline_service import PipelineService
from backend.services.sse_manager import SSEManager

router = APIRouter()


def _get_services(request: Request):
    return request.app.state.task_store, request.app.state.sse_manager, request.app.state.pipeline_service


@router.post("/api/analysis/{task_id}/self-audit", status_code=202)
async def create_self_audit(
    task_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
):
    """上传企业文件,启动自资质审验(复用已有标书分析报告)。"""
    task_store, sse_manager, pipeline_svc = _get_services(request)

    # 验证父分析任务存在且已完成
    parent = task_store.get_task(task_id)
    if not parent:
        raise HTTPException(status_code=404, detail="分析任务不存在")
    if parent.status != "completed" or not parent.report:
        raise HTTPException(status_code=400, detail="分析任务未完成,无法启动自审")

    tmp_dir = Path(tempfile.mkdtemp(prefix="bidaselfaudit_"))
    enterprise_paths: list[str] = []
    enterprise_names: list[str] = []

    for f in files:
        safe_name = Path(f.filename).name if f.filename else "upload.bin"
        dest = tmp_dir / safe_name
        content = await f.read()
        dest.write_bytes(content)
        enterprise_paths.append(str(dest))
        enterprise_names.append(safe_name)

    if not enterprise_paths:
        raise HTTPException(status_code=400, detail="未上传企业文件")

    task = task_store.create_self_audit_task(task_id, enterprise_names)
    tender_report = parent.report
    background_tasks.add_task(
        _run_self_audit_bg, pipeline_svc, task_id, tender_report, enterprise_paths, tmp_dir
    )
    return task


async def _run_self_audit_bg(
    pipeline_svc: PipelineService,
    task_id: str,
    tender_report: dict,
    enterprise_paths: list[str],
    tmp_dir: Path,
):
    try:
        await pipeline_svc.run_self_audit_async(task_id, tender_report, enterprise_paths)
    except Exception:
        pass
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.get("/api/analysis/{task_id}/self-audit")
async def get_self_audit(task_id: str, request: Request) -> SelfAuditTaskInfo:
    """获取自审任务状态和结果。"""
    task_store, _, _ = _get_services(request)
    task = task_store.get_self_audit_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="自审任务不存在")
    return task


async def _sse_event_generator(task_id: str, sse_manager: SSEManager, request: Request):
    sse_id = task_id + "_self_audit"
    q = sse_manager.create_queue(sse_id)
    try:
        while True:
            if await request.is_disconnected():
                break
            try:
                item = await asyncio.wait_for(q.get(), timeout=15.0)
            except asyncio.TimeoutError:
                yield {"event": "heartbeat", "data": ""}
                continue
            yield {
                "event": item["event"],
                "data": json.dumps(item["data"], ensure_ascii=False),
            }
            if item["event"] in ("complete", "error"):
                break
    finally:
        sse_manager.remove_queue(sse_id)


@router.get("/api/analysis/{task_id}/self-audit/sse")
async def self_audit_sse(task_id: str, request: Request):
    """自审 SSE 进度推送。"""
    sse_manager: SSEManager = request.app.state.sse_manager
    return EventSourceResponse(_sse_event_generator(task_id, sse_manager, request))
