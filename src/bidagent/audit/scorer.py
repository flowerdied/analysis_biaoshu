"""自资质审验:标书要求 vs 企业能力 → 匹配 + 打分。"""
import logging
from bidagent.models import (
    DimensionFinding, EnterpriseCapability, AuditMatch, AuditReport,
    RegulationRule, Report,
)

logger = logging.getLogger(__name__)


def match_requirements(
    requirements: list[DimensionFinding],
    capabilities: list[EnterpriseCapability],
    hidden_reqs: list[DimensionFinding] | None = None,
) -> list[AuditMatch]:
    """逐条标书要求(含隐藏要求)匹配企业能力。返回匹配结果列表。"""
    all_reqs = list(requirements) + (list(hidden_reqs) if hidden_reqs else [])
    matches: list[AuditMatch] = []

    for req in all_reqs:
        if not req.found and not req.hidden:
            continue  # 跳过标书未找到且非隐藏的维度
        if req.requirement_type == "信息性":
            continue  # 信息性要求不需要审查匹配

        best, best_score = _find_best_match(req, capabilities)
        level, gap, risk = _assess_match(req, best, best_score)

        matches.append(AuditMatch(
            requirement_id=req.dimension_id,
            requirement_text=f"{req.dimension_name}: {req.value}" if req.value else req.dimension_name,
            requirement_type=req.requirement_type,
            matched=best is not None,
            level=level,
            matched_capability=best,
            gap=gap,
            score=best_score,
            risk_flag=risk,
        ))

    return matches


def score_audit(report: Report, capabilities: list[EnterpriseCapability]) -> AuditReport:
    """完整审查:匹配 → 打分 → AuditReport。"""
    matches = match_requirements(
        report.dimensions, capabilities, report.hidden_dimensions
    )

    fatal = sum(1 for m in matches if m.risk_flag == "废标风险" and m.level == "不满足")
    partial = sum(1 for m in matches if m.level == "部分满足")
    satisfied = sum(1 for m in matches if m.level == "满足")

    # 评分项加权得分
    scored = [m for m in matches if m.requirement_type == "评分项"]
    total = sum(m.score for m in scored)
    mscore = max(len(scored) * 1.0, 1.0)

    return AuditReport(
        tender_doc_id=report.doc_id,
        capabilities=capabilities,
        matches=matches,
        fatal_count=fatal,
        partial_count=partial,
        satisfied_count=satisfied,
        total_score=total,
        max_score=mscore,
    )


def _find_best_match(
    req: DimensionFinding, capabilities: list[EnterpriseCapability]
) -> tuple[EnterpriseCapability | None, float]:
    """在能力列表中找与标书要求最匹配的一项。返回(best, score=0~1)。"""
    req_text = _req_text(req)
    best, best_score = None, 0.0

    for cap in capabilities:
        cap_text = f"{cap.name} {cap.detail}"
        score = _overlap_score(req_text, cap_text)
        if score > best_score:
            best, best_score = cap, score

    return (best, best_score) if best_score >= 0.1 else (None, 0.0)


def _req_text(req: DimensionFinding) -> str:
    """组合标书要求的可搜索文本。"""
    parts = [req.dimension_name, req.value]
    for e in req.evidence:
        parts.append(e.verbatim_quote)
    return " ".join(parts)


def _overlap_score(a: str, b: str) -> float:
    """简单 bigram 重叠评分(0~1)。"""
    from bidagent.inference.hidden_infer import _bigrams
    bi_a = _bigrams(a)
    bi_b = _bigrams(b)
    if not bi_a or not bi_b:
        return 0.0
    return len(bi_a & bi_b) / len(bi_a | bi_b)


def _assess_match(
    req: DimensionFinding, best: EnterpriseCapability | None, score: float
) -> tuple[str, str, str]:
    """根据匹配结果输出判定等级、差距描述、风险标记。"""
    if best is None:
        gap = f"企业材料中未找到与'{req.dimension_name}'匹配的能力/资质"
        if req.requirement_type == "实质性":
            return "不满足", gap, "废标风险"
        return "不满足", gap, "失分风险"

    if score >= 0.5:
        return "满足", "", "正常"
    elif score >= 0.2:
        gap = f"企业能力与要求部分匹配(匹配度={score:.0%}),请核实"
        if req.requirement_type == "实质性":
            return "部分满足", gap, "废标风险"
        return "部分满足", gap, "失分风险"
    else:
        gap = f"匹配度过低({score:.0%}),可能存在差距"
        if req.requirement_type == "实质性":
            return "不满足", gap, "废标风险"
        return "不满足", gap, "失分风险"
