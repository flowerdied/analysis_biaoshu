"""Excel (.xlsx) parser.

xlsx has no page concept, so page_start/page_end use sequential numbering
across sheets (1, 2, 3...) and the sheet name (stored in section_path) is
used as the primary locator. table_type is guessed from the sheet name
(评分/资格/报价) for dimension routing.

Known limitations:
- OOXML `.xlsx` only (legacy binary `.xls` is rejected up-front, since openpyxl
  cannot read OLE2 .xls files).
- `data_only=True` reads CACHED formula values; files never opened in Excel may
  yield empty formula cells (the cached value is absent).
- Merged cells: with `values_only=True` only the anchor (top-left) cell carries
  the value; merged ranges therefore produce sparse rows (data is not lost, it
  just lives in the anchor cell).
- Cell formatting: `str()` rendering is imperfect — floats may show a trailing
  `.0`, and dates render as their repr. Acceptable for extraction, not for
  pretty display.
- No `wb.close()` is needed in default (non-read_only) mode; if switching to
  `read_only=True` for performance on huge sheets, add an explicit close.
"""
from pathlib import Path

from openpyxl import load_workbook

from bidagent.models import Chunk

_SHEET_TYPE_KEYWORDS = {
    "评分": ["评分", "评标", "打分"],
    "资格": ["资格", "资质", "审查"],
    "报价": ["报价", "价格", "限价", "工程量"],
}


def _guess_table_type(sheet_name: str) -> str | None:
    for label, kws in _SHEET_TYPE_KEYWORDS.items():
        if any(k in sheet_name for k in kws):
            return label
    return None


def parse_xlsx(path: str, doc_id: str) -> list[Chunk]:
    # Legacy .xls guard: must run BEFORE load_workbook, which raises an opaque
    # error on OLE2 binary files. The router maps both .xls and .xlsx to this
    # function, so we need to reject .xls explicitly here.
    if Path(path).suffix.lower() == ".xls":
        raise ValueError(
            "legacy .xls not supported (openpyxl reads only .xlsx); "
            "convert to .xlsx first (e.g. LibreOffice: soffice --convert-to xlsx)"
        )

    # 常见 XLSX 失败：外部链接、密码保护、特殊格式导致的异常。
    # 先用标准模式，失败则降级到只读模式（read_only 不解析外部链接，更宽容）。
    try:
        wb = load_workbook(path, data_only=True)
    except Exception:
        wb = load_workbook(path, data_only=True, read_only=True)
    # 按字符数分批（而非固定行数），保证每个 chunk 塞进 LLM prompt 后不超上下文窗口。
    # 表格 chunk 在 chunker 中不会被切分（保持表结构），所以这里必须控制单 chunk 大小。
    # DeepSeek 上下文 ~128K tokens，中文约 1 char ≈ 2 tokens，留 prompt 模板余量后设 ~20K chars。
    _BATCH_MAX_CHARS = 20_000

    def _flush_batch(batch_rows: list[str], batch_seq: int, sheet_name: str, table_type: str | None) -> Chunk:
        return Chunk(
            id=f"{doc_id}-sheet{si}-b{batch_seq}",
            doc_id=doc_id,
            page_start=batch_seq, page_end=batch_seq,
            section_path=sheet_name,
            content="\n".join(batch_rows),
            chunk_type="table",
            table_type=table_type,
        )

    chunks: list[Chunk] = []
    seq = 0
    for si, ws in enumerate(wb.worksheets, start=1):
        ttype = _guess_table_type(ws.title)
        batch_rows: list[str] = []
        batch_seq = 0
        empty_streak = 0
        for row in ws.iter_rows(values_only=True):
            cells = ["" if c is None else str(c) for c in row]
            if not any(cell.strip() for cell in cells):
                empty_streak += 1
                if empty_streak >= 50:
                    break  # avoid walking thousands of trailing empty rows
                continue
            empty_streak = 0
            batch_rows.append("| " + " | ".join(cells) + " |")
            # 按字符数检查：当前批次内容总长超过阈值则 flush
            if sum(len(r) for r in batch_rows) >= _BATCH_MAX_CHARS:
                batch_seq += 1
                seq += 1
                chunks.append(_flush_batch(batch_rows, seq, ws.title, ttype))
                batch_rows = []
        # flush remaining rows
        if batch_rows:
            batch_seq += 1
            seq += 1
            chunks.append(_flush_batch(batch_rows, seq, ws.title, ttype))
    return chunks
