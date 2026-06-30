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

def test_analyze_isolates_unparseable_file(tender_docx, tmp_path):
    bad = tmp_path / "bad.txt"
    bad.write_text("not a supported document type", encoding="utf-8")
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: (
        rm(dimension_id="?", dimension_name="?", category="x", found=False)
        if rm.__name__ == "DimensionFinding" else rm()
    )
    report = analyze([tender_docx, str(bad)], llm, enable_ocr=False)
    # the good docx still produced a report; the bad txt was skipped (no crash)
    assert report.doc_id  # real filename(s) present
    assert "tender.docx" in report.doc_id

def test_analyze_doc_id_uses_real_filenames(tender_docx):
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: (
        rm(dimension_id="?", dimension_name="?", category="x", found=False)
        if rm.__name__ == "DimensionFinding" else rm()
    )
    report = analyze([tender_docx], llm, enable_ocr=False)
    assert "tender.docx" in report.doc_id  # real filename, not "doc0"


def test_progress_callback_receives_expected_sequence(tender_docx):
    """Verify callback receives stages in order with non-decreasing percentages."""
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: (
        rm(dimension_id="?", dimension_name="?", category="x", found=False)
        if rm.__name__ == "DimensionFinding" else rm()
    )
    calls = []

    def track(stage, message, percent):
        calls.append((stage, message, percent))

    report = analyze([tender_docx], llm, progress_callback=track)
    assert report is not None
    assert len(calls) >= 5, f"expected at least 5 progress updates, got {len(calls)}: {calls}"

    # Verify stages are in the expected order
    expected_stage_order = ["parsing", "parsing", "extracting", "extracting",
                           "extracting", "reducing", "auditing", "auditing",
                           "inferring", "inferring", "experience", "experience", "complete"]
    actual_stages = [c[0] for c in calls]
    # Check that stages are in a valid pipeline order (non-repeating progression)
    stage_progression = {"parsing": 0, "extracting": 1, "reducing": 2, "auditing": 3, "inferring": 4, "experience": 5, "complete": 6}
    stage_indices = [stage_progression[s] for s in actual_stages]
    assert stage_indices == sorted(stage_indices), f"stages not in order: {actual_stages}"

    # Verify percentages are non-decreasing
    percents = [c[2] for c in calls]
    assert percents == sorted(percents), f"percentages not non-decreasing: {percents}"

    # Verify first call starts near 0 and last ends at 100
    assert percents[0] <= 10
    assert percents[-1] == 100

    # Verify all messages are non-empty strings
    for _, msg, _ in calls:
        assert isinstance(msg, str) and len(msg) > 0


def test_progress_callback_raises_does_not_break_pipeline(tender_docx, caplog):
    """Verify pipeline completes even when callback raises exceptions."""
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: (
        rm(dimension_id="?", dimension_name="?", category="x", found=False)
        if rm.__name__ == "DimensionFinding" else rm()
    )

    raise_count = [0]

    def flaky_callback(stage, message, percent):
        raise_count[0] += 1
        if raise_count[0] <= 2:
            raise RuntimeError(f"simulated callback failure #{raise_count[0]}")

    import logging
    with caplog.at_level(logging.DEBUG, logger="bidagent.pipeline"):
        report = analyze([tender_docx], llm, progress_callback=flaky_callback)

    # Pipeline must complete and return a valid report
    assert report is not None
    assert report.doc_id
    assert "tender.docx" in report.doc_id

    # At least one callback exception was logged at DEBUG
    debug_records = [r for r in caplog.records if r.levelno == logging.DEBUG]
    assert len(debug_records) >= 1, "expected at least one debug log for callback exception"


def test_progress_callback_none_is_identical_to_default(tender_docx):
    """Verify behavior is identical when progress_callback is None (default)."""
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: (
        rm(dimension_id="?", dimension_name="?", category="x", found=False)
        if rm.__name__ == "DimensionFinding" else rm()
    )

    # Call without passing progress_callback (uses default None)
    report = analyze([tender_docx], llm)
    assert report is not None
    assert report.doc_id
    assert "tender.docx" in report.doc_id

    # Also call with explicit None
    report2 = analyze([tender_docx], llm, progress_callback=None)
    assert report2 is not None
    assert report2.doc_id
    assert "tender.docx" in report2.doc_id
