from bidagent.models import DimensionFinding, Conflict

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
            distinct_values = {g.value for g in positives if g.value}
            if len(distinct_values) > 1:
                conflicts.append(Conflict(
                    dimension_id=dim_id,
                    description=f"维度 {dim_id} 在多处出现不一致取值: {sorted(distinct_values)}",
                    pages=sorted({e.page for g in positives for e in g.evidence}),
                ))
            merged.append(base)
        else:
            # 全部 found=false → 保留一条作为"未找到"信号
            merged.append(group[0].model_copy(deep=True))
    return merged, conflicts
