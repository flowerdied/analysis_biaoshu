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
