import fitz
from bidagent.models import Chunk

def _run_paddle(path: str) -> list[tuple[int, str]]:
    """真实 OCR:惰性导入。可被测试 monkeypatch 替换。"""
    # NOTE: this targets the PaddleOCR 2.x API (ocr.ocr(..., cls=True), nested-list result
    # [[[box],(text,conf)],...]). PaddleOCR 3.x (May 2025) broke this API (predict(), new
    # result shape). pyproject pins paddleocr<3 for the [ocr] extra. If you upgrade, port
    # this function to the 3.x API and re-validate against a real scanned PDF.
    try:
        from paddleocr import PaddleOCR
    except Exception as exc:
        raise RuntimeError("PaddleOCR 未安装,请安装 [ocr] extra") from exc
    ocr = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
    results = []
    doc = fitz.open(path)
    try:
        for i, page in enumerate(doc, start=1):
            # 2x matrix ~144 DPI — default 72 DPI is too low for accurate OCR on scanned pages
            res = ocr.ocr(page.get_pixmap(matrix=fitz.Matrix(2, 2)).tobytes("png"), cls=True)
            text = ""
            for line in (res or []):
                for box, (txt, conf) in line or []:
                    text += txt + "\n"
            results.append((i, text))
        return results
    finally:
        doc.close()

def parse_scanned_pdf(path: str, doc_id: str) -> list[Chunk]:
    pages = _run_paddle(path)
    chunks: list[Chunk] = []
    for page_no, text in pages:
        if not text.strip():
            continue
        chunks.append(Chunk(
            id=f"{doc_id}-ocr{page_no}",
            doc_id=doc_id,
            page_start=page_no, page_end=page_no,
            content=text.strip(),
            chunk_type="text",
        ))
    return chunks
