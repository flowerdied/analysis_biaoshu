"""源文件服务 + 页面截图。"""
from fastapi import APIRouter, Request, HTTPException, Query
from fastapi.responses import FileResponse, Response
import os
import fitz

router = APIRouter(prefix="/api/files", tags=["files"])


@router.get("/{task_id}/source")
async def serve_source(task_id: str, request: Request):
    """返回原始标书文件。"""
    task = request.app.state.task_store.get_task(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    source_dir = getattr(task, "source_dir", "") or ""
    if not source_dir or not os.path.isdir(source_dir):
        raise HTTPException(404, "源文件未找到")

    files = [f for f in os.listdir(source_dir) if os.path.isfile(os.path.join(source_dir, f))]
    if not files:
        raise HTTPException(404, "源文件未找到")

    source_path = os.path.join(source_dir, files[0])
    return FileResponse(source_path, media_type="application/octet-stream")


@router.get("/{task_id}/screenshot")
async def page_screenshot(task_id: str, page: int = Query(1), request: Request = None):
    """返回标书指定页的截图(PNG)。PDF用 fitz 渲染;docx/xls 返回原文文本片段。"""
    task = request.app.state.task_store.get_task(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    source_dir = getattr(task, "source_dir", "") or ""
    if not source_dir or not os.path.isdir(source_dir):
        raise HTTPException(404, "源文件未找到")

    files = [f for f in os.listdir(source_dir) if os.path.isfile(os.path.join(source_dir, f))]
    if not files:
        raise HTTPException(404, "源文件未找到")

    source_path = os.path.join(source_dir, files[0])
    ext = os.path.splitext(source_path)[1].lower()

    if ext == ".pdf":
        doc = fitz.open(source_path)
        page_idx = max(0, min(page - 1, len(doc) - 1))
        pix = doc[page_idx].get_pixmap(dpi=150)
        img_bytes = pix.tobytes("png")
        doc.close()
        return Response(content=img_bytes, media_type="image/png")
    else:
        # docx/xls: 无原生页码，尝试从报告维度的证据中查找对应文本
        chunk_text = "(无法定位原文)"
        task_report = getattr(task, "report", None)
        if task_report:
            dims = (task_report.get("dimensions") if isinstance(task_report, dict) else []) or []
            for d in dims:
                ev = (d.get("evidence") if isinstance(d, dict) else []) or []
                if ev and ev[0].get("verbatim_quote", "").strip():
                    chunk_text = ev[0]["verbatim_quote"]
                    break
        return Response(
            content=f"<html><body style='font-family:sans-serif;padding:20px;white-space:pre-wrap'>{chunk_text}</body></html>",
            media_type="text/html; charset=utf-8",
        )
