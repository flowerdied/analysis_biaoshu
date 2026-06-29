from docx import Document
import pytest
from bidagent.pipeline import analyze
from bidagent.llm.client import FakeLLMClient
from bidagent.models import DimensionFinding, Evidence

@pytest.fixture
def tender_docx(tmp_path):
    p = tmp_path / "tender.docx"
    doc = Document()
    doc.add_heading("投标人须知", level=1)
    doc.add_paragraph("本项目最高限价 100 万元。评分办法采用综合评估法。")
    doc.save(str(p))
    return str(p)

def test_analyze_full_pipeline(tender_docx):
    llm = FakeLLMClient()
    def handler(prompt, rm, tier):
        if rm.__name__ != "DimensionFinding":
            return rm()
        if "维度【最高限价】" in prompt:
            # chunk_id left empty → extractor backfills the real chunk id; page 0 (docx)
            return DimensionFinding(dimension_id="D2", dimension_name="最高限价", category="价格",
                found=True, value="100万元", requirement_type="实质性",
                evidence=[Evidence(page=0, verbatim_quote="最高限价 100 万元", chunk_id="")],
                confidence=0.9, risk_flag="废标风险")
        return DimensionFinding(dimension_id="?", dimension_name="?", category="x", found=False)
    llm.extract_handler = handler
    report = analyze([tender_docx], llm, enable_ocr=False)
    assert report.doc_id
    ids = [d.dimension_id for d in report.dimensions]
    assert "D2" in ids
    # D8 保证金 标书里没有 → 应进 missing 或 found=false
    assert "D8" in report.missing_dimensions or any(d.dimension_id == "D8" and not d.found for d in report.dimensions)
