from bidagent.models import Chunk, Evidence, DimensionFinding, Conflict, Report, Feedback, DimensionSpec, CandidatePattern

def test_chunk_defaults():
    c = Chunk(id="c1", doc_id="d1", page_start=3, page_end=3, content="x")
    assert c.chunk_type == "text"
    assert c.section_path == ""

def test_dimension_finding_defaults():
    f = DimensionFinding(dimension_id="D1", dimension_name="资质", category="资格", found=True, value="一级")
    assert f.requirement_type == "信息性"
    assert f.risk_flag == "正常"
    assert f.confidence == 0.0
    assert f.evidence == []

def test_report_construct():
    r = Report(doc_id="d1", dimensions=[], missing_dimensions=["D8"], conflicts=[])
    assert r.missing_dimensions == ["D8"]

def test_dimension_spec():
    s = DimensionSpec(id="D1", name="资质", category="资格", requirement_type="实质性",
                      find_hints=["资质"], locate_in=["投标人须知"])
    assert s.find_hints == ["资质"]

def test_candidate_pattern():
    p = CandidatePattern(dimension_name="保证金", find_hints=["保证金"], locate_in=["投标人须知"], reason="常被漏")
    assert p.reason == "常被漏"
