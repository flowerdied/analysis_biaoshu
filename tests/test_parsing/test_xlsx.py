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
