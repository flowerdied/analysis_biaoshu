"""分析任务 API — 上传、查询、反馈。"""
import os
import shutil
import tempfile
import logging
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Request, HTTPException, BackgroundTasks
from backend.schemas import (
    AnalysisCreateResponse, TaskInfo, FeedbackRequest, PatternsResponse, PatternApproveRequest,
)
from backend.services.pipeline_service import PipelineService

router = APIRouter()
logger = logging.getLogger(__name__)


def _get_services(request: Request):
    return request.app.state.task_store, request.app.state.sse_manager, request.app.state.pipeline_service


@router.get("/api/health/llm")
async def health_llm(request: Request):
    """诊断端点：检查 LLM 是否可用。"""
    llm = request.app.state.llm
    if llm is None:
        return {"llm_available": False, "message": "LLM 未配置，请设置 BIDAGENT_API_KEY 环境变量"}
    # 尝试一次简单的 complete 调用来验证连通性
    try:
        result = llm.complete("回复'OK'，不要任何其他内容。", tier="tier1")
        return {"llm_available": True, "message": "LLM 连接正常", "test_response": result[:100]}
    except Exception as e:
        return {"llm_available": False, "message": f"LLM 连接失败: {str(e)[:200]}"}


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

    # 持久化源文件到 output/{task_id_hex}/source/ 供后续文件服务访问
    import uuid
    temp_task_id = uuid.uuid4().hex[:12]
    source_dir = Path(out_dir) / temp_task_id / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    source_subdir = ""
    for fp in file_paths:
        src = Path(fp)
        dest_persist = source_dir / src.name
        if not dest_persist.exists():
            shutil.copy2(fp, str(dest_persist))
    source_subdir = str(source_dir.resolve())

    # 上传后:如果是 doc/docx,顺便转一份 PDF 供截图用
    render_pdf: str = ""
    for fname in os.listdir(source_dir):
        fpath = os.path.join(source_dir, fname)
        ext = os.path.splitext(fpath)[1].lower()
        if ext == ".pdf":
            render_pdf = fpath
            continue
        if ext in (".doc", ".docx"):
            try:
                from bidagent.parsing.office_convert import find_soffice, convert_to
                if find_soffice():
                    import tempfile as _tmp
                    tmp = _tmp.mkdtemp()
                    pdf_path = convert_to(fpath, "pdf", tmp)
                    dest = os.path.join(source_dir, os.path.splitext(fname)[0] + "_preview.pdf")
                    shutil.move(pdf_path, dest)
                    render_pdf = dest
                    logger.info("已生成预览 PDF: %s", dest)
            except Exception:
                logger.warning("预览 PDF 生成失败(截图将不可用)", exc_info=True)

    task = task_store.create_task(doc_names, source_dir=source_subdir)
    if render_pdf:
        task_store.set_render_pdf(task.task_id, render_pdf)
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
    patterns, extraction_status = pipeline_svc.apply_feedback(task_id, feedback)
    request.app.state._pending_patterns = getattr(request.app.state, '_pending_patterns', {})
    request.app.state._pending_patterns[task_id] = patterns
    return PatternsResponse(patterns=patterns, extraction_status=extraction_status)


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
