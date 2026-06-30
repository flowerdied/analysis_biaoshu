"""自资质审验 API:上传标书 + 企业文件 → 异步匹配打分 + 答疑。"""
import json
import asyncio
import shutil
import tempfile
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Request, BackgroundTasks
from sse_starlette.sse import EventSourceResponse
from backend.schemas import SelfAuditTaskInfo
from backend.services.pipeline_service import PipelineService
from backend.services.sse_manager import SSEManager

router = APIRouter(prefix="/api/self-audit", tags=["self-audit"])


def _get_services(request: Request):
    return request.app.state.task_store, request.app.state.sse_manager, request.app.state.pipeline_service


@router.post("", status_code=202)
async def create_self_audit(
    request: Request,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
):
    """上传标书+企业文件,启动自审。第一个文件=标书,其余=企业文件。"""
    task_store, sse_manager, pipeline_svc = _get_services(request)

    tmp_dir = Path(tempfile.mkdtemp(prefix="bidaselfaudit_"))
    tender_path = None
    enterprise_paths: list[str] = []

    for f in files:
        safe_name = Path(f.filename).name if f.filename else "upload.bin"
        dest = tmp_dir / safe_name
        content = await f.read()
        dest.write_bytes(content)
        if tender_path is None:
            tender_path = str(dest)
        else:
            enterprise_paths.append(str(dest))

    if tender_path is None:
        return SelfAuditTaskInfo(task_id="", status="failed", error="未上传标书文件")

    task = task_store.create_self_audit_task(
        tender_name=Path(tender_path).name,
        enterprise_names=[Path(p).name for p in enterprise_paths],
    )
    background_tasks.add_task(
        _run_self_audit_bg, pipeline_svc, task.task_id, tender_path, enterprise_paths, tmp_dir
    )
    return task


async def _run_self_audit_bg(
    pipeline_svc: PipelineService,
    task_id: str,
    tender_path: str,
    enterprise_paths: list[str],
    tmp_dir: Path,
):
    try:
        await pipeline_svc.run_self_audit_async(task_id, tender_path, enterprise_paths)
    except Exception:
        pass
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.get("/{task_id}")
async def get_self_audit(task_id: str, request: Request) -> SelfAuditTaskInfo:
    """获取自审任务状态和结果。"""
    task_store, _, _ = _get_services(request)
    task = task_store.get_self_audit_task(task_id)
    if not task:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


async def _sse_event_generator(task_id: str, sse_manager: SSEManager, request: Request):
    q = sse_manager.create_queue(task_id)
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
        sse_manager.remove_queue(task_id)


@router.get("/{task_id}/sse")
async def self_audit_sse(task_id: str, request: Request):
    """自审 SSE 进度推送。"""
    sse_manager: SSEManager = request.app.state.sse_manager
    return EventSourceResponse(_sse_event_generator(task_id, sse_manager, request))
