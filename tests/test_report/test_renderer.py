from bidagent.report.renderer import render_report
from bidagent.models import DimensionFinding, Evidence, Report, Conflict


def test_render_includes_value_page_and_quote():
    f = DimensionFinding(dimension_id="D2", dimension_name="最高限价", category="价格", found=True,
                         value="100 万元", requirement_type="实质性", risk_flag="废标风险",
                         evidence=[Evidence(page=3, verbatim_quote="限价 100 万", chunk_id="c1")],
                         confidence=0.9)
    r = Report(doc_id="doc1", dimensions=[f], missing_dimensions=["D8"], conflicts=[])
    md = render_report(r)
    assert "最高限价" in md
    assert "100 万元" in md
    assert "P3" in md or "页 3" in md or "第 3 页" in md
    assert "限价 100 万" in md
    assert "D8" in md  # 缺失维度


def test_render_flags_conflicts():
    r = Report(doc_id="d", dimensions=[], missing_dimensions=[],
               conflicts=[Conflict(dimension_id="D2", description="不一致", pages=[1, 3])])
    md = render_report(r)
    assert "不一致" in md


def test_render_found_false_no_value_no_evidence():
    f = DimensionFinding(dimension_id="D9", dimension_name="投标有效期", category="商务", found=False)
    r = Report(doc_id="d", dimensions=[f], missing_dimensions=[], conflicts=[])
    md = render_report(r)
    assert "❌ 否" in md
    assert "内容" not in md       # no value line
    assert "来源" not in md       # no evidence line


def test_render_empty_report():
    r = Report(doc_id="empty", dimensions=[], missing_dimensions=[], conflicts=[])
    md = render_report(r)
    assert "(无)" in md           # the empty-list placeholders


def test_render_confidence_format():
    f = DimensionFinding(dimension_id="D2", dimension_name="限价", category="价格", found=True,
                         value="x", confidence=0.9)
    r = Report(doc_id="d", dimensions=[f], missing_dimensions=[], conflicts=[])
    md = render_report(r)
    assert "90%" in md


def test_render_conflict_pages_joined():
    r = Report(doc_id="d", dimensions=[], missing_dimensions=[],
               conflicts=[Conflict(dimension_id="D2", description="不一致", pages=[1, 3])])
    md = render_report(r)
    assert "页 1, 3" in md         # joined, not "页 [1, 3]"
