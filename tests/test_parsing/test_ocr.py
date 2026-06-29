import pytest
from bidagent.parsing import pdf_scanned

def test_missing_paddle_raises_clear_error(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "paddleocr", None)
    with pytest.raises(RuntimeError, match="PaddleOCR 未安装"):
        pdf_scanned.parse_scanned_pdf("x.pdf", "d1")

def test_parse_with_stub_engine(monkeypatch, tmp_path):
    import fitz
    p = tmp_path / "scan.pdf"
    doc = fitz.open(); pg = doc.new_page(); pg.insert_text((72,72), "ignored")
    doc.save(str(p)); doc.close()
    def fake_run(path):
        return [(1, "限价金额 100 万元")]
    monkeypatch.setattr(pdf_scanned, "_run_paddle", fake_run, raising=False)
    chunks = pdf_scanned.parse_scanned_pdf(str(p), "d1")
    assert chunks and "限价" in chunks[0].content and chunks[0].page_start == 1
