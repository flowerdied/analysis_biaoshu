from bidagent.inference.hidden_infer import (
    infer_hidden_requirements, _already_covered, _suggests_risk,
    _regulation_to_finding, _case_to_finding,
)
from bidagent.models import (
    DimensionFinding, Evidence, RegulationRule, RegulationTrigger, Report,
)
from bidagent.regulations.regulation_lib import load_seed_regulations


def _dim(dim_id, value, found=True):
    return DimensionFinding(dimension_id=dim_id, dimension_name=dim_id, category="x",
                            found=found, value=value,
                            evidence=[Evidence(page=1, verbatim_quote=value, chunk_id="c1")])


def test_already_covered_true_when_overlap():
    dims = [_dim("D1", "投标人需具备建筑装修装饰工程专业承包一级资质")]
    assert _already_covered("施工企业应具备相应资质等级", dims) is True


def test_already_covered_false_when_no_overlap():
    dims = [_dim("D1", "投标人需具备建筑装修装饰工程专业承包一级资质")]
    assert _already_covered("需开设农民工工资专用账户", dims) is False


def test_suggests_risk_flags_negative_keywords():
    assert _suggests_risk("某项目因串通投标被废标并处罚款") is True
    assert _suggests_risk("一切正常按要求提交") is False


def test_regulation_to_finding_has_hidden_true():
    r = RegulationRule(id="R1", law="招标投标法", article="第三条",
                       trigger=RegulationTrigger(keywords=["施工"], condition="any"),
                       implied_requirement="必须依法招标", requirement_type="实质性",
                       grade="法律强制")
    f = _regulation_to_finding(r)
    assert f.hidden is True
    assert f.dimension_id.startswith("H_")
    assert "招标投标法" in f.evidence[0].verbatim_quote
    assert f.risk_flag == "废标风险"


def test_infer_triggers_on_qualification_keyword():
    seed = load_seed_regulations()
    dims = [_dim("D1", "投标人须具备建筑装修装饰工程专业承包一级资质")]
    report = Report(doc_id="d", dimensions=dims, missing_dimensions=[], conflicts=[])
    hidden = infer_hidden_requirements(report, seed, experience_store=None)
    # D1 + "资质" 应触发 R2/R15/R16 等(招标投标法26条、建筑法12/26条)
    assert len(hidden) >= 1
    assert all(f.hidden for f in hidden)
    # 所有值都应该 grounded
    assert all(f.evidence[0].verbatim_quote for f in hidden)


def test_infer_skips_already_covered():
    # D3 已提到保修期 → R20(保修期)应被覆盖跳过的场景确认至少有一条规则被触发但不重复计入 hidden
    seed = load_seed_regulations()
    dims = [_dim("D1", "联合体各方均应当具备相应资格条件，由同一专业的单位组成的联合体按较低资质确定等级")]
    report = Report(doc_id="d", dimensions=dims, missing_dimensions=[], conflicts=[])
    hidden = infer_hidden_requirements(report, seed, experience_store=None)
    # R3 联合体规则已被显式覆盖 → 不应以 hidden 形式出现
    r3_hidden = [h for h in hidden if "R3" in h.dimension_id]
    assert len(r3_hidden) == 0
