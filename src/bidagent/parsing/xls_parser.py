"""Legacy Excel (.xls) parser via xlrd.

Mirrors xlsx_parser.parse_xlsx output shape exactly: one table chunk per
non-empty sheet, markdown "| a | b |" rows, table_type guessed from the
sheet name, page_start/page_end use sequential numbering (the sheet
name in section_path is the primary locator), and a 50-empty-row tail cap.
"""
import xlrd

from bidagent.models import Chunk
from bidagent.parsing.xlsx_parser import _guess_table_type


def parse_xls(path: str, doc_id: str) -> list[Chunk]:
    book = xlrd.open_workbook(path)
    chunks: list[Chunk] = []
    seq = 0
    for si in range(book.nsheets):
        ws = book.sheet_by_index(si)
        rows = []
        empty_streak = 0
        for rx in range(ws.nrows):
            cells = [_cell_str(c) for c in ws.row(rx)]
            if not any(s.strip() for s in cells):
                empty_streak += 1
                if empty_streak >= 50:
                    break  # 避免遍历几千行尾随空行
                continue
            empty_streak = 0
            rows.append("| " + " | ".join(cells) + " |")
        if not rows:
            continue
        seq += 1
        chunks.append(Chunk(
            id=f"{doc_id}-sheet{si + 1}",
            doc_id=doc_id,
            page_start=seq, page_end=seq,  # xls 无页码，用表格序号定位
            section_path=ws.name,
            content="\n".join(rows),
            chunk_type="table",
            table_type=_guess_table_type(ws.name),
        ))
    return chunks


def _cell_str(cell) -> str:
    """xlrd Cell → 字符串。数字尽量去掉无意义的 .0。"""
    v = cell.value
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if v is None:
        return ""
    return str(v)
