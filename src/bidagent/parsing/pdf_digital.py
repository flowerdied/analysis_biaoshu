from pathlib import Path

import fitz
import pymupdf4llm

from bidagent.models import Chunk
from bidagent.parsing.chunker import looks_like_table


def is_scanned_pdf(path: str, min_text_chars: int = 20) -> bool:
    """任意一页有可抽文字则视为数字版;否则判为扫描件。

    判定规则:只要存在某一页的可抽取纯文本字符数 >= min_text_chars,即认为
    该 PDF 是"数字版"(born-digital,文字可选可搜);否则视为扫描件,需走 OCR。
    """
    # TODO(robustness): "any single page has text => digital" misclassifies scanned bids
    # that carry a digital cover/title page. Consider requiring a fraction of pages with
    # extractable text (e.g. >=50%) once we have real scanned samples to tune against.
    doc = fitz.open(path)
    try:
        for page in doc:
            if len(page.get_text().strip()) >= min_text_chars:
                return False
        return True
    finally:
        doc.close()


def parse_digital_pdf(path: str, doc_id: str) -> list[Chunk]:
    """将数字版 PDF 逐页转为 markdown,每页产出一个 Chunk。

    API 说明:pymupdf4llm.to_markdown(path, page_chunks=True) 返回 list,
    每个元素是 dict(实为 defaultdict),包含键:
      - 'text'        : 该页的 markdown 文本
      - 'metadata'    : dict,其中 'page_number' 为页码(1-based)
      - 'toc_items'   : 目录项
      - 'page_boxes'  : 版面框
    本实现通过 'text' 取正文,通过 metadata['page_number'] 取页码。
    """
    pages = pymupdf4llm.to_markdown(str(path), page_chunks=True)
    chunks: list[Chunk] = []
    for idx, pg in enumerate(pages, start=1):
        if isinstance(pg, dict):
            text = pg.get("text") or ""
            meta = pg.get("metadata") or {}
            # pymupdf4llm 使用 'page_number'(1-based);兼容 'page' 字段
            page_no = meta.get("page_number") or meta.get("page") or idx
        else:
            text = str(pg)
            page_no = idx
        if not text.strip():
            continue
        chunks.append(
            Chunk(
                id=f"{doc_id}-p{page_no}",
                doc_id=doc_id,
                page_start=page_no,
                page_end=page_no,
                content=text.strip(),
                chunk_type="table" if looks_like_table(text) else "text",
            )
        )
    return chunks
