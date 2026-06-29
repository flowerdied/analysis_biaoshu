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
            # 先按归一化值分组(去掉货币/标点/空格差异,让 "100万元"/"100 万元"/"人民币100万元" 算同值)
            norm_groups: dict[str, list[str]] = {}
            for g in positives:
                if g.value:
                    norm_groups.setdefault(_normalize_value(g.value), []).append(g.value)
            # 冲突检测:只在"同一事项(去数字后骨架相同)但数字矛盾"时判冲突。
            # 标书一个维度常有多侧面(付款=预付款/质保金/违约),骨架不同 → 互补,不算冲突
            # (各侧面见 evidence);只有同事项给不同数字(如 50万 vs 80万、工期60天 vs 90天)才算真冲突。
            skeletons: dict[str, list[str]] = {}
            for norm, originals in norm_groups.items():
                skel = re.sub(r"\d+", "", norm).strip()
                skeletons.setdefault(skel, []).append(originals[0])
            real_conflicts = [sk for sk, vals in skeletons.items() if len(vals) > 1 and sk]
            if real_conflicts:
                desc = "; ".join(
                    f"同一事项『{sk}』出现矛盾取值: {skeletons[sk]}" for sk in real_conflicts
                )
                conflicts.append(Conflict(
                    dimension_id=dim_id,
                    description=desc,
                    pages=sorted({e.page for g in positives for e in g.evidence}),
                ))
            merged.append(base)
        else:
            # 全部 found=false → 保留一条作为"未找到"信号
            merged.append(group[0].model_copy(deep=True))
    return merged, conflicts
