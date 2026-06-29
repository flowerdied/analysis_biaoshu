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
