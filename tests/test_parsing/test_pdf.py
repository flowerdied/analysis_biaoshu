import fitz
import pytest
from bidagent.parsing.pdf_digital import is_scanned_pdf, parse_digital_pdf


@pytest.fixture
def text_pdf(tmp_path):
    # fitz 默认 base-14 字体不含 CJK 字形,中文会被替换成方块导致抽取乱码。
    # 这里用 PyMuPDF 内置的 CJK 字体('china-s')插入,确保文字可被正确抽取。
    p = tmp_path / "t.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72), "投标人须知前附表 限价金额 100 万元 整 投标截止时间", fontname="china-s"
    )
    doc.save(str(p))
    doc.close()
    return str(p)


def test_is_scanned_false_for_text_pdf(text_pdf):
    assert is_scanned_pdf(text_pdf) is False


def test_is_scanned_true_when_no_text(tmp_path):
    p = tmp_path / "blank.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(str(p))
    doc.close()
    assert is_scanned_pdf(str(p)) is True


def test_parse_digital_pdf_emits_page_chunk(text_pdf):
    chunks = parse_digital_pdf(text_pdf, "doc1")
    assert len(chunks) >= 1
    c = chunks[0]
    assert c.doc_id == "doc1"
    assert c.page_start == 1 and c.page_end == 1
    assert "限价" in c.content
