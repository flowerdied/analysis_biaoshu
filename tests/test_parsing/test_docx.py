from docx import Document
import pytest
from bidagent.parsing.docx_parser import parse_docx

@pytest.fixture
def sample_docx(tmp_path):
    p = tmp_path / "t.docx"
    doc = Document()
    doc.add_heading("投标人须知", level=1)
    doc.add_paragraph("投标人须具备相应资质等级。")
    doc.add_heading("资格要求", level=2)
    doc.add_paragraph("项目经理不少于 3 人。")
    doc.save(str(p))
    return str(p)

def test_parse_docx_emits_chunks_with_section(sample_docx):
    chunks = parse_docx(sample_docx, "doc1")
    assert len(chunks) >= 1
    joined = "\n".join(c.content for c in chunks)
    assert "资质" in joined and "项目经理" in joined
    assert all(c.page_start == 0 for c in chunks)  # docx has no native page numbers
    assert any("投标人须知" in c.section_path for c in chunks)

def test_parse_docx_rejects_legacy_doc(tmp_path):
    # legacy .doc not readable by python-docx -> clear error
    p = tmp_path / "legacy.doc"
    p.write_bytes(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1")  # OLE2 magic bytes
    with pytest.raises(ValueError, match="legacy .doc"):
        parse_docx(str(p), "doc1")

@pytest.fixture
def docx_with_table(tmp_path):
    p = tmp_path / "tbl.docx"
    doc = Document()
    doc.add_heading("评分标准", level=1)
    t = doc.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "评分项"; t.cell(0, 1).text = "权重"
    t.cell(1, 0).text = "技术";   t.cell(1, 1).text = "40"
    doc.save(str(p))
    return str(p)

def test_parse_docx_table_becomes_table_chunk(docx_with_table):
    chunks = parse_docx(docx_with_table, "docT")
    table_chunks = [c for c in chunks if c.chunk_type == "table"]
    assert len(table_chunks) == 1
    tc = table_chunks[0]
    assert "评分项" in tc.content and "40" in tc.content
    assert tc.page_start == 0  # docx, no native page

def test_parse_docx_multi_level_heading_reset(tmp_path):
    p = tmp_path / "ml.docx"
    doc = Document()
    doc.add_heading("第一章", level=1); doc.add_paragraph("内容一")
    doc.add_heading("第一节", level=2); doc.add_paragraph("内容二")
    doc.add_heading("第二章", level=1); doc.add_paragraph("内容三")
    doc.save(str(p))
    chunks = parse_docx(str(p), "docM")
    by_content = {c.content: c.section_path for c in chunks}
    # "内容二" sits under 第一章 / 第一节
    assert by_content.get("内容一") == "第一章"
    assert by_content.get("内容二") == "第一章 / 第一节"
    # H1 after H2 resets cleanly — "内容三" is under 第二章 alone, NOT nested under 第一章/第一节
    assert by_content.get("内容三") == "第二章"
