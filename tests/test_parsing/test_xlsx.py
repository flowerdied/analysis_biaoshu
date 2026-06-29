from openpyxl import Workbook

import pytest

from bidagent.parsing.xlsx_parser import parse_xlsx


@pytest.fixture
def sample_xlsx(tmp_path):
    p = tmp_path / "t.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "评分标准"
    ws.append(["评分项", "权重"])
    ws.append(["技术方案", 40])
    ws.append(["价格", 30])
    wb.save(str(p))
    return str(p)


def test_parse_xlsx_emits_one_table_chunk_per_sheet(sample_xlsx):
    chunks = parse_xlsx(sample_xlsx, "doc1")
    assert len(chunks) == 1
    c = chunks[0]
    assert c.chunk_type == "table"
    assert c.table_type == "评分"
    assert "技术方案" in c.content and "40" in c.content


def test_parse_xlsx_multi_sheet(tmp_path):
    p = tmp_path / "multi.xlsx"
    wb = Workbook()
    wb.active.title = "评分标准"
    wb.active.append(["评分项", "权重"]); wb.active.append(["技术", 40])
    ws2 = wb.create_sheet("资格审查表")
    ws2.append(["项目", "要求"]); ws2.append(["资质", "一级"])
    ws3 = wb.create_sheet("说明")           # unrecognized name → table_type None
    ws3.append(["备注", "内容"])
    wb.save(str(p))
    chunks = parse_xlsx(str(p), "docM")
    assert len(chunks) == 3
    by_section = {c.section_path: c for c in chunks}
    assert by_section["评分标准"].table_type == "评分"
    assert by_section["资格审查表"].table_type == "资格"
    assert by_section["说明"].table_type is None


def test_parse_xlsx_empty_sheet_skipped(tmp_path):
    p = tmp_path / "empty.xlsx"
    wb = Workbook()
    wb.active.title = "空表"   # no data rows
    wb.save(str(p))
    assert parse_xlsx(str(p), "docE") == []


def test_parse_xlsx_rejects_legacy_xls(tmp_path):
    p = tmp_path / "legacy.xls"
    p.write_bytes(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1")  # OLE2 magic bytes
    with pytest.raises(ValueError, match="legacy .xls"):
        parse_xlsx(str(p), "doc1")
