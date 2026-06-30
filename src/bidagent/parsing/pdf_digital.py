import re
from pathlib import Path

import fitz
import pymupdf4llm

from bidagent.models import Chunk
from bidagent.parsing.chunker import looks_like_table

# markdown 表头分隔行,如 |---|---| 或 |:--:|---|
_HEADER_SEP_RE = re.compile(r"^\s*\|[\s:|-]+\|\s*$")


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
            # 防御：确保 page_no 始终 >= 1（0-based API 或异常元数据时兜底到 idx）
            if not isinstance(page_no, int) or page_no < 1:
                page_no = idx
        else:
            text = str(pg)
            page_no = idx
        if not text.strip():
            continue
        content = text.strip()
        chunks.append(
            Chunk(
                id=f"{doc_id}-p{page_no}",
                doc_id=doc_id,
                page_start=page_no,
                page_end=page_no,
                content=content,
                chunk_type="table" if looks_like_table(content) else "text",
            )
        )
    return _merge_cross_page_tables(chunks)


def _merge_cross_page_tables(chunks: list[Chunk]) -> list[Chunk]:
    """合并被分页打断的同一张表(仅 PDF 跨页场景)。

    相邻两个 table chunk,若后者是前者的续表(前者以表行结尾、后者以表行
    或表头分隔行开头),则合并:内容拼接,page_end 扩展到后者的页。
    """
    merged: list[Chunk] = []
    for ch in chunks:
        if (
            ch.chunk_type == "table"
            and merged
            and merged[-1].chunk_type == "table"
            and _is_table_continuation(ch.content, merged[-1].content)
        ):
            prev = merged[-1]
            prev.content = prev.content + "\n" + ch.content
            prev.page_end = ch.page_end
        else:
            merged.append(ch)
    return merged


def _is_table_continuation(current: str, prev: str) -> bool:
    """当前页是否像上一张表的续表。

    判定:上一页以表格行(含 |)结尾,且当前页第一行是表格行
    (普通数据行,或表头分隔行 |---|——跨页续表常见现象)。
    """
    prev_lines = [l for l in prev.splitlines() if l.strip()]
    cur_lines = [l for l in current.splitlines() if l.strip()]
    if not prev_lines or not cur_lines:
        return False
    prev_ends_table = "|" in prev_lines[-1]
    cur_starts_table = "|" in cur_lines[0] or bool(_HEADER_SEP_RE.match(cur_lines[0]))
    return prev_ends_table and cur_starts_table
