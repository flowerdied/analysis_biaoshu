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

def test_value_formatting_diff_does_not_conflict():
    # same value, different formatting/currency → NOT a conflict after normalization
    fs = [_f("D2", "人民币100万元", 1, 0.8), _f("D2", "100 万元", 3, 0.9), _f("D2", "¥100万元整", 5, 0.7)]
    merged, conflicts = reduce_findings(fs)
    assert conflicts == []
    assert merged[0].confidence == 0.9

def test_same_value_no_conflict():
    fs = [_f("D2", "100 万", 1, 0.8), _f("D2", "100 万", 3, 0.85)]
    merged, conflicts = reduce_findings(fs)
    assert conflicts == []
    assert merged[0].confidence == 0.85  # max

def test_positive_and_notfound_mix_drops_notfound():
    pos = _f("D2", "100 万", 1, 0.8, found=True)
    nf = _f("D2", "", 0, 0.0, found=False)
    merged, conflicts = reduce_findings([pos, nf])
    assert len(merged) == 1
    assert merged[0].found is True
    assert conflicts == []

def test_multi_dimension_independence():
    fs = [_f("D2", "100 万", 1, 0.8), _f("D8", "50 万", 2, 0.9)]
    merged, conflicts = reduce_findings(fs)
    assert len(merged) == 2
    assert conflicts == []
    assert {m.dimension_id for m in merged} == {"D2", "D8"}
