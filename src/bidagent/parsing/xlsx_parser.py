"""Excel (.xlsx) parser.

xlsx has no page concept, so page_start/page_end are set to 0 ("unknown page")
and the sheet name (stored in section_path) is used as the primary locator.
table_type is guessed from the sheet name (评分/资格/报价) for dimension routing.

openpyxl loads only OOXML .xlsx, not legacy binary .xls.
"""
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
    wb = load_workbook(path, data_only=True)
    chunks: list[Chunk] = []
    for si, ws in enumerate(wb.worksheets, start=1):
        rows = []
        for row in ws.iter_rows(values_only=True):
            cells = ["" if c is None else str(c) for c in row]
            if any(cell.strip() for cell in cells):
                rows.append("| " + " | ".join(cells) + " |")
        if not rows:
            continue
        chunks.append(Chunk(
            id=f"{doc_id}-sheet{si}",
            doc_id=doc_id,
            page_start=0, page_end=0,  # xlsx 无页码,以 sheet 名定位
            section_path=ws.title,
            content="\n".join(rows),
            chunk_type="table",
            table_type=_guess_table_type(ws.title),
        ))
    return chunks
