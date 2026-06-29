import fitz
import pytest
from bidagent.parsing.pdf_digital import is_scanned_pdf, parse_digital_pdf


@pytest.fixture
def text_pdf(tmp_path):
    p = tmp_path / "t.pdf"
    doc = fitz.open()
    page = doc.new_page()
    # ASCII text with default font (helv) — deterministic & portable; parser is font-agnostic
    # insert_text returns the line count (>=1) on success, 0 if nothing inserted
    rc = page.insert_text((72, 72), "Tender Notice maximum price 100 million yuan")
    assert rc >= 1, "insert_text failed; fixture not usable"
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
    assert "maximum price" in c.content


@pytest.fixture
def multi_page_pdf(tmp_path):
    p = tmp_path / "multi.pdf"
    doc = fitz.open()
    for label in ["PAGE ONE content here", "PAGE TWO content here"]:
        page = doc.new_page()
        # insert_text returns the line count (>=1) on success, 0 if nothing inserted
        rc = page.insert_text((72, 72), label)
        assert rc >= 1
    doc.save(str(p))
    doc.close()
    return str(p)


def test_parse_digital_pdf_multi_page_numbers(multi_page_pdf):
    chunks = parse_digital_pdf(multi_page_pdf, "docM")
    assert len(chunks) == 2
    assert chunks[0].page_start == 1 and chunks[0].page_end == 1
    assert chunks[1].page_start == 2 and chunks[1].page_end == 2
    assert "PAGE ONE" in chunks[0].content
    assert "PAGE TWO" in chunks[1].content
