"""推理引擎:从显式维度 + 法规库 + 经验库推断隐藏应标要求。

不做独立 LLM 调用 —— 纯规则触发 + RAG。每条结果 grounded 到法条/案例编号。
"""
import logging
from bidagent.models import DimensionFinding, RegulationRule, Report, Evidence
from bidagent.regulations.regulation_lib import find_triggered_rules
from bidagent.memory.vector_store import ExperienceStore

logger = logging.getLogger(__name__)


def infer_hidden_requirements(
    report: Report,
    regulations: list[RegulationRule],
    experience_store: ExperienceStore | None = None,
) -> list[DimensionFinding]:
    """审计后独立阶段:规则触发 + 经验库 RAG → 隐藏应标要求清单。

    每条结果:
      - hidden=True
      - evidence[0].chunk_id = 法规id 或经验文本片段(用于溯源)
      - confidence = 0.95(法律强制) / 0.7(行政法规) / 0.5(其他)
    """
    hidden: list[DimensionFinding] = []
    found_dims = [d for d in report.dimensions if d.found]

    # ---- 路径 1: 法规触发 ----
    triggered = find_triggered_rules(found_dims, regulations)
    for rule in triggered:
        if _already_covered(rule.implied_requirement, found_dims):
            continue
        hidden.append(_regulation_to_finding(rule))
    if triggered:
        logger.info("法规触发 %d 条规则 → %d 条隐藏要求", len(triggered), len(hidden))

    # ---- 路径 2: 经验库 RAG ----
    if experience_store is not None:
        try:
            for dim in found_dims:
                query = f"{dim.dimension_name}: {dim.value}"
                cases = experience_store.query_experience(query, k=2)
                for case in cases:
                    if _suggests_risk(case):
                        hidden.append(_case_to_finding(case, dim.dimension_name))
        except Exception:
            logger.warning("经验库 RAG 查询异常(已忽略)", exc_info=True)

    return hidden


def _bigrams(text: str) -> set[str]:
    """2-gram 滑动窗口,用于中文语义重叠判定(比单字重叠判别力强得多)。"""
    return {text[i:i+2] for i in range(len(text)-1)}

def _already_covered(requirement: str, found_dims: list[DimensionFinding]) -> bool:
    """检查隐含要求是否已被显式维度覆盖(避免重复)。

    用 bigram 重叠率判定 —— 中文单字重叠(如'的''应''投标')太容易≥40%导致假"已覆盖",
    bigram 的判别力强得多:只有真正讨论同一事项时才会有高 bigram 重叠。
    """
    req_bi = _bigrams(requirement)
    if not req_bi:
        return False
    for dim in found_dims:
        dim_text = dim.value + " " + " ".join(e.verbatim_quote for e in dim.evidence)
        dim_bi = _bigrams(dim_text)
        overlap = len(req_bi & dim_bi) / len(req_bi)
        if overlap > 0.12:  # 12% bigram 重叠 → 语义已覆盖
            return True
    return False


def _grade_to_risk(grade: str) -> str:
    return {"法律强制": "废标风险", "行政法规": "废标风险", "行业惯例": "失分风险"}.get(grade, "正常")


def _regulation_to_finding(rule: RegulationRule) -> DimensionFinding:
    return DimensionFinding(
        dimension_id=f"H_{rule.id}",
        dimension_name=f"[{rule.grade}] {rule.law}{rule.article}",
        category="法律",
        found=True,
        value=rule.implied_requirement,
        suggestion=rule.suggestion,
        requirement_type=rule.requirement_type,
        evidence=[Evidence(
            page=0,
            verbatim_quote=f"【{rule.law} {rule.article}】{rule.implied_requirement}",
            chunk_id=rule.id,
        )],
        hidden=True,
        confidence=0.95 if rule.grade == "法律强制" else 0.7,
        risk_flag=_grade_to_risk(rule.grade),
    )


def _suggests_risk(case_text: str) -> bool:
    """简单启发式:经验文本中出现风险关键词则视为需提示的风险。"""
    risk_kw = {"废标", "否决", "处罚", "罚款", "无效", "不予受理", "驳回", "取消资格",
               "弄虚", "串通", "围标", "挂靠", "遗漏", "退回"}
    return any(kw in case_text for kw in risk_kw)


def _case_to_finding(case_text: str, dim_name: str) -> DimensionFinding:
    snippet = case_text[:300]
    return DimensionFinding(
        dimension_id=f"H_exp_{hash(snippet) % 99999:05d}",
        dimension_name=f"[风险提示] 历史案例({dim_name})",
        category="法律",
        found=True,
        value=f"历史案例/经验提示: {snippet}",
        requirement_type="信息性",
        evidence=[Evidence(page=0, verbatim_quote=snippet, chunk_id="experience")],
        hidden=True,
        confidence=0.5,
    )
