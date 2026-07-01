"""源文件服务 + 页面截图。"""
from fastapi import APIRouter, Request, HTTPException, Query
from fastapi.responses import FileResponse, Response
import json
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
async def page_screenshot(task_id: str, page: int = Query(1), chunk_id: str = Query(""), request: Request = None):
    """返回标书指定页的截图(PNG)。PDF用 fitz 渲染;非PDF返回原文文本片段(HTML)。

    支持 chunk_id 查询参数:当非PDF时,若提供 chunk_id,则从 chunks.json 中查找对应分块原文。
    """
    task = request.app.state.task_store.get_task(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    source_dir = getattr(task, "source_dir", "") or ""
    if not source_dir or not os.path.isdir(source_dir):
        raise HTTPException(404, "源文件未找到")

    # 1. 优先使用 render_pdf (转换后的 PDF)
    render_pdf = getattr(task, "render_pdf", "") or ""
    if render_pdf and os.path.exists(render_pdf):
        pdf_to_use = render_pdf
    else:
        # 2. 查找 *_preview.pdf (doc/docx 转换产物)
        pdf_preview = ""
        files_in_source = [f for f in os.listdir(source_dir) if os.path.isfile(os.path.join(source_dir, f))]
        for fn in files_in_source:
            if fn.lower().endswith("_preview.pdf"):
                pdf_preview = os.path.join(source_dir, fn)
                break
        # 3. 原文件本身是 PDF
        if pdf_preview and os.path.exists(pdf_preview):
            pdf_to_use = pdf_preview
        else:
            source_files = [f for f in files_in_source
                           if not f.lower().endswith("_preview.pdf")]
            if not source_files:
                raise HTTPException(404, "源文件未找到")
            source_path = os.path.join(source_dir, source_files[0])
            ext = os.path.splitext(source_path)[1].lower()
            if ext == ".pdf":
                pdf_to_use = source_path
            else:
                # 4. 非PDF: chunk_id 查找 或 证据文本回退
                chunk_text = ""
                if chunk_id:
                    chunk_text = _find_chunk_in_output(source_dir, chunk_id)
                if not chunk_text:
                    # 回退到证据文本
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

    # PDF 渲染
    doc = fitz.open(pdf_to_use)
    page_idx = max(0, min(page - 1, len(doc) - 1))
    pix = doc[page_idx].get_pixmap(dpi=150)
    img_bytes = pix.tobytes("png")
    doc.close()
    return Response(content=img_bytes, media_type="image/png")


def _find_chunk_in_output(source_dir: str, chunk_id: str) -> str:
    """在 output 目录下搜索 chunks.json,返回 chunk_id 对应的 content。"""
    import glob as _glob
    # source_dir 是 output/<task_id>/source/,其祖父目录是 output/
    output_root = os.path.dirname(os.path.dirname(source_dir))
    if not os.path.isdir(output_root):
        return ""
    for root, _dirs, files in os.walk(output_root):
        for fn in files:
            if fn == "chunks.json":
                try:
                    data = json.loads(open(os.path.join(root, fn), encoding="utf-8").read())
                    for ch in data:
                        if ch.get("id") == chunk_id:
                            return ch.get("content", "")
                except Exception:
                    continue
    return ""
