from bidagent.extraction.reducer import reduce_findings
from bidagent.models import DimensionFinding, Evidence

def _f(dim_id, value, page, conf, found=True):
    return DimensionFinding(dimension_id=dim_id, dimension_name=dim_id, category="x", found=found,
                            value=value, confidence=conf,
                            evidence=[Evidence(page=page, verbatim_quote=value, chunk_id=f"c{page}")])

def test_merge_same_dim_dedupes_evidence_and_max_conf():
    fs = [_f("D2", "100 万", 1, 0.8), _f("D2", "100 万", 3, 0.9)]
    merged, conflicts = reduce_findings(fs)
    assert len(merged) == 1
    assert merged[0].confidence == 0.9
    assert len(merged[0].evidence) == 2  # 不同页/不同引用

def test_conflict_when_different_values():
    fs = [_f("D2", "100 万", 1, 0.8), _f("D2", "120 万", 3, 0.7)]
    merged, conflicts = reduce_findings(fs)
    assert len(conflicts) == 1
    assert conflicts[0].dimension_id == "D2"
    assert set(conflicts[0].pages) == {1, 3}

def test_found_false_kept_as_missing_signal():
    fs = [_f("D8", "", 0, 0.0, found=False)]
    merged, conflicts = reduce_findings(fs)
    assert merged[0].found is False
