from bidagent.models import RegulationRule, RegulationTrigger


def test_regulation_rule_construct():
    r = RegulationRule(id="R1", law="招标投标法", article="第26条",
                       trigger=RegulationTrigger(dimension_id="D1", keywords=["联合体", "资质"], condition="any"),
                       implied_requirement="联合体各方均应当具备相应资格条件",
                       requirement_type="实质性", grade="法律强制")
    assert r.trigger.condition == "any"
    assert r.grade == "法律强制"


def test_trigger_defaults():
    t = RegulationTrigger()
    assert t.dimension_id is None
    assert t.keywords == []
    assert t.condition == "any"


def test_load_regulations_has_at_least_25():
    from bidagent.regulations.regulation_lib import load_seed_regulations
    regs = load_seed_regulations()
    assert len(regs) >= 25
