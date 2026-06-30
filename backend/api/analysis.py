"""分析任务 API — 上传、查询、反馈。"""
import os
import shutil
import tempfile
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Request, HTTPException, BackgroundTasks
from backend.schemas import (
    AnalysisCreateResponse, TaskInfo, FeedbackRequest, PatternsResponse, PatternApproveRequest,
)
from backend.services.pipeline_service import PipelineService

router = APIRouter()


def _get_services(request: Request):
    return request.app.state.task_store, request.app.state.sse_manager, request.app.state.pipeline_service


@router.post("/api/analysis", status_code=202)
async def create_analysis(
    request: Request,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
):
    task_store, sse_manager, pipeline_svc = _get_services(request)

    tmp_dir = Path(tempfile.mkdtemp(prefix="bidagent_upload_"))
    file_paths: list[str] = []
    doc_names: list[str] = []
    for f in files:
        safe_name = Path(f.filename).name if f.filename else "upload.bin"
        dest = tmp_dir / safe_name
        content = await f.read()
        dest.write_bytes(content)
        file_paths.append(str(dest))
        doc_names.append(safe_name)

    out_dir = os.environ.get("BIDAGENT_OUTPUT_DIR", "output")
    task = task_store.create_task(doc_names)
    background_tasks.add_task(_run_analysis_bg, pipeline_svc, task.task_id, file_paths, out_dir, tmp_dir)

    return AnalysisCreateResponse(task_id=task.task_id)


async def _run_analysis_bg(pipeline_svc: PipelineService, task_id: str, file_paths: list[str], out_dir: str, tmp_dir: Path):
    try:
        await pipeline_svc.run_analysis(task_id, file_paths, out_dir)
    except Exception:
        pass
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.get("/api/analysis/{task_id}")
async def get_analysis(task_id: str, request: Request) -> TaskInfo:
    task_store, _, _ = _get_services(request)
    task = task_store.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.post("/api/analysis/{task_id}/feedback")
async def submit_feedback(task_id: str, feedback: FeedbackRequest, request: Request) -> PatternsResponse:
    _, _, pipeline_svc = _get_services(request)
    patterns = pipeline_svc.apply_feedback(task_id, feedback)
    request.app.state._pending_patterns = getattr(request.app.state, '_pending_patterns', {})
    request.app.state._pending_patterns[task_id] = patterns
    return PatternsResponse(patterns=patterns)


@router.get("/api/analysis/{task_id}/patterns")
async def get_patterns(task_id: str, request: Request) -> PatternsResponse:
    pending = getattr(request.app.state, '_pending_patterns', {})
    patterns = pending.get(task_id, [])
    return PatternsResponse(patterns=patterns)


@router.post("/api/analysis/{task_id}/patterns/approve")
async def approve_patterns(task_id: str, body: PatternApproveRequest, request: Request):
    _, _, pipeline_svc = _get_services(request)
    pending = getattr(request.app.state, '_pending_patterns', {})
    patterns = pending.get(task_id, [])
    for idx in body.approved:
        if 0 <= idx < len(patterns):
            pipeline_svc.approve_pattern(patterns[idx], approved=True)
    for idx in body.rejected:
        if 0 <= idx < len(patterns):
            pipeline_svc.approve_pattern(patterns[idx], approved=False)
    pending.pop(task_id, None)
    return {"ok": True}
