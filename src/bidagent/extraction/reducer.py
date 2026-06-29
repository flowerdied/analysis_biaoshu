from bidagent.models import DimensionFinding, Conflict

import re

_CURRENCY_RE = re.compile(r"(人民币|rmb|¥|￥)", re.IGNORECASE)
_PUNCT_RE = re.compile(r"[，,。.、；;：:\s]")

def _normalize_value(v: str) -> str:
    """Normalize a free-text value for comparison: strip currency markers, punctuation,
    whitespace, and common suffixes so '人民币100万元'/'100 万元'/'¥100万元整' compare equal."""
    if not v:
        return ""
    s = _CURRENCY_RE.sub("", v)
    s = _PUNCT_RE.sub("", s)
    s = s.replace("元", "").replace("整", "")
    return s.strip().lower()

def reduce_findings(
    findings: list[DimensionFinding],
) -> tuple[list[DimensionFinding], list[Conflict]]:
    by_dim: dict[str, list[DimensionFinding]] = {}
    for f in findings:
        by_dim.setdefault(f.dimension_id, []).append(f)

    merged: list[DimensionFinding] = []
    conflicts: list[Conflict] = []
    for dim_id, group in by_dim.items():
        positives = [g for g in group if g.found]
        if positives:
            base = max(positives, key=lambda g: g.confidence).model_copy(deep=True)
            # 合并 evidence(按 (page, quote) 去重)
            seen, ev = set(), []
            for g in positives:
                for e in g.evidence:
                    key = (e.page, e.verbatim_quote)
                    if key not in seen:
                        seen.add(key); ev.append(e)
            base.evidence = ev
            base.confidence = max(g.confidence for g in positives)
            # TODO(tuning): confidence currently = max across chunks, ignoring corroboration.
            # A single confident chunk beats many agreeing lower-confidence chunks. Consider
            # boosting when multiple chunks AGREE on the same normalized value. Needs real
            # tender data to calibrate; conflict detection + critic compensate for now.
            # group distinct values by normalized form so formatting/currency variants
            # ("100万元" / "100 万元" / "人民币100万元") don't trigger false conflicts
            norm_groups: dict[str, list[str]] = {}
            for g in positives:
                if g.value:
                    norm_groups.setdefault(_normalize_value(g.value), []).append(g.value)
            if len(norm_groups) > 1:
                conflicts.append(Conflict(
                    dimension_id=dim_id,
                    description=f"维度 {dim_id} 在多处出现不一致取值: {sorted(norm_groups.keys())}",
                    pages=sorted({e.page for g in positives for e in g.evidence}),
                ))
            merged.append(base)
        else:
            # 全部 found=false → 保留一条作为"未找到"信号
            merged.append(group[0].model_copy(deep=True))
    return merged, conflicts
