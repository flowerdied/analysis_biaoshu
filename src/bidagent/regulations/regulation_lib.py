from pathlib import Path
import yaml
from bidagent.models import RegulationRule

_YAML = Path(__file__).parent / "regulations.yaml"


def load_seed_regulations() -> list[RegulationRule]:
    raw = yaml.safe_load(_YAML.read_text(encoding="utf-8"))
    return [RegulationRule(**item) for item in raw]


def load_regulations(extra: list[RegulationRule] | None = None) -> list[RegulationRule]:
    """YAML 种子 + SQLite 扩展项(extra)。extra 优先(同 id 覆盖),新 id 追加。"""
    seed = load_seed_regulations()
    if not extra:
        return seed
    by_id = {r.id: r for r in seed}
    for e in extra:
        by_id[e.id] = e
    return list(by_id.values())


def find_triggered_rules(dimensions, regulations) -> list[RegulationRule]:
    """找出所有被当前显式维度触发的法规规则。
    触发条件: dimension_id 匹配(或无限制)+ keywords 命中(按 condition:any/all)。"""
    triggered: list[RegulationRule] = []
    dims_by_id = {d.dimension_id: d for d in dimensions if d.found}
    all_text = " ".join(d.value + " " + " ".join(e.verbatim_quote for e in d.evidence)
                        for d in dimensions if d.found)

    for rule in regulations:
        trig = rule.trigger
        # dimension filter
        if trig.dimension_id and trig.dimension_id not in dims_by_id:
            continue
        if not trig.keywords:
            triggered.append(rule)
            continue
        # keyword matching
        text_to_search = all_text if not trig.dimension_id else (
            dims_by_id[trig.dimension_id].value + " " +
            " ".join(e.verbatim_quote for e in dims_by_id[trig.dimension_id].evidence))
        matches = [kw for kw in trig.keywords if kw in text_to_search]
        if trig.condition == "any" and matches:
            triggered.append(rule)
        elif trig.condition == "all" and len(matches) == len(trig.keywords):
            triggered.append(rule)
    return triggered
