import pytest
from bidagent.audit.scorer import match_requirements, score_audit, _find_best_match, _overlap_score
from bidagent.models import (
    DimensionFinding, Evidence, EnterpriseCapability, Report,
)


def _req(dim_id, value, req_type="实质性", found=True):
    return DimensionFinding(dimension_id=dim_id, dimension_name=dim_id, category="资格",
                            found=found, value=value, requirement_type=req_type,
                            evidence=[Evidence(page=1, verbatim_quote=value, chunk_id="c1")])


def _cap(cap_type, name, detail=""):
    return EnterpriseCapability(type=cap_type, name=name, detail=detail,
                                source_file="f.pdf", chunk_id="c1")


def test_find_best_match_perfect():
    req = _req("D1", "投标人须具备建筑装修装饰工程专业承包一级资质")
    caps = [_cap("资质", "建筑装修装饰工程专业承包", "壹级")]
    best, score = _find_best_match(req, caps)
    assert best is not None and score > 0.3


def test_find_best_match_no_match():
    req = _req("D1", "投标人须具备水利水电工程总承包特级")
    caps = [_cap("资质", "建筑装修装饰", "壹级")]
    best, score = _find_best_match(req, caps)
    assert best is None or score < 0.2


def test_match_requirements_marks_fatal():
    req = _req("D1", "投标人须具备施工总承包特级资质", "实质性")
    caps = [_cap("资质", "建筑装修装饰", "贰级")]  # 不匹配
    matches = match_requirements([req], caps)
    assert any(m.level == "不满足" and m.risk_flag == "废标风险" for m in matches)


def test_score_audit_counts_fatal():
    dim = _req("D1", "需一级资质", "实质性")
    report = Report(doc_id="d", dimensions=[dim], missing_dimensions=[], conflicts=[])
    caps = []
    result = score_audit(report, caps)
    assert result.fatal_count >= 1
    assert result.satisfied_count == 0


def test_overlap_score_symmetric():
    assert _overlap_score("建筑装修装饰工程专业承包一级资质",
                          "建筑装修装饰工程专业承包壹级") > 0.3
    assert _overlap_score("水利水电", "建筑装修") < 0.1
