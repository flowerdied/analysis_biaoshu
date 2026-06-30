import xlwt
import pytest
from bidagent.parsing.xls_parser import parse_xls
from bidagent.parsing.router import parse_file, detect_type

@pytest.fixture
def sample_xls(tmp_path):
    p = tmp_path / "t.xls"
    wb = xlwt.Workbook()
    ws = wb.add_sheet("评分标准")
    ws.write(0, 0, "评分项"); ws.write(0, 1, "权重")
    ws.write(1, 0, "技术方案"); ws.write(1, 1, 40)
    ws.write(2, 0, "价格"); ws.write(2, 1, 30)
    wb.save(str(p))
    return str(p)

def test_parse_xls_emits_table_chunk(sample_xls):
    chunks = parse_xls(sample_xls, "doc1")
    assert len(chunks) == 1
    c = chunks[0]
    assert c.chunk_type == "table"
    assert c.table_type == "评分"
    assert c.page_start == 1 and c.section_path == "评分标准"  # 表格序号从 1 开始
    joined = c.content
    assert "技术方案" in joined and "40" in joined and "价格" in joined

def test_detect_type_xls():
    assert detect_type("data.xls") == "xlsx"   # routed under xlsx kind

def test_router_routes_xls_to_xls_parser(sample_xls):
    # parse_file on a .xls must succeed (not raise the openpyxl legacy error)
    chunks = parse_file(sample_xls, "doc1")
    assert len(chunks) == 1
    assert chunks[0].table_type == "评分"

def test_parse_xls_int_cell_no_trailing_zero(tmp_path):
    # a numeric cell stored as float 40.0 should render as "40" not "40.0"
    p = tmp_path / "n.xls"
    wb = xlwt.Workbook(); ws = wb.add_sheet("S"); ws.write(0, 0, "x"); ws.write(0, 1, 40)
    wb.save(str(p))
    c = parse_xls(str(p), "d")[0]
    assert "| 40 |" in c.content
