"""推理引擎：从显式维度 + 法规库 + 经验库推断隐藏应标要求。

路径 1 — 法规触发：纯规则匹配（确定性），每条 grounded 到法条编号。
路径 2 — 经验判断：LLM 阅读当前报告摘要 + 全量经验库，全局判断哪些经验对本文档最重要。
"""

import json
import logging
import re

from bidagent.models import DimensionFinding, RegulationRule, Report, Evidence
from bidagent.regulations.regulation_lib import find_triggered_rules
from bidagent.memory.vector_store import ExperienceStore
from bidagent.llm.client import LLMClient

logger = logging.getLogger(__name__)


def infer_hidden_requirements(
    report: Report,
    regulations: list[RegulationRule],
    llm: LLMClient | None = None,
    experience_store: ExperienceStore | None = None,
) -> list[DimensionFinding]:
    """审计后独立阶段：规则触发 + 经验 LLM 全局判断 → 隐藏应标要求清单。"""
    hidden: list[DimensionFinding] = []
    found_dims = [d for d in report.dimensions if d.found]

    # ---- 路径 1: 法规触发（纯规则，不经过 LLM） ----
    triggered = find_triggered_rules(found_dims, regulations)
    for rule in triggered:
        if _already_covered(rule.implied_requirement, found_dims):
            continue
        hidden.append(_regulation_to_finding(rule))
    if triggered:
        logger.info("法规触发 %d 条规则 → %d 条隐藏要求", len(triggered), len(hidden))

    # ---- 路径 2: LLM 全局判断经验重要度 ----
    if experience_store is not None and experience_store.count() > 0:
        try:
            experiences = experience_store.get_all_experiences()
            if experiences:
                selected = _llm_select_important_experiences(report, experiences, llm)
                for exp_text, reason in selected:
                    hidden.append(_experience_to_finding(exp_text, reason))
                if selected:
                    logger.info("LLM 从 %d 条经验中选定 %d 条重要经验", len(experiences), len(selected))
        except Exception:
            logger.warning("经验 LLM 判断失败(已忽略)", exc_info=True)

    return hidden


def _build_report_summary(report: Report) -> str:
    """构建报告摘要，供 LLM 判断经验重要度。"""
    hit_lines = []
    for d in report.dimensions:
        if d.found and d.confidence >= 0.3:
            val = d.value[:80] if d.value else "(无内容)"
            hit_lines.append(f"- [{d.dimension_id}] {d.dimension_name}({d.requirement_type}): {val}")
    hit_text = "\n".join(hit_lines[:30]) if hit_lines else "(无命中维度)"

    missing_text = ", ".join(report.missing_dimensions) if report.missing_dimensions else "(无遗漏)"

    conflict_text = ""
    if report.conflicts:
        conflict_lines = [
            f"- {c.dimension_id}: {c.description[:80]}" for c in report.conflicts[:5]
        ]
        conflict_text = "\n".join(conflict_lines)
    else:
        conflict_text = "(无冲突)"

    return (
        f"【当前标书分析结果】\n"
        f"已命中维度:\n{hit_text}\n\n"
        f"系统检测的遗漏维度: {missing_text}\n\n"
        f"冲突（同一维度多处不一致）:\n{conflict_text}"
    )


def _llm_select_important_experiences(
    report: Report, experiences: list[str], llm: LLMClient | None
) -> list[tuple[str, str]]:
    """让 LLM 阅读当前报告和全部经验，选出对本文档最重要的几条。

    返回 [(经验文本, 重要性理由), ...]
    """
    if llm is None:
        return []

    # 经验太多时截断（保留最近 30 条，避免超 token 限制）
    exp_list = experiences[-30:]
    exp_text = "\n".join(f"{i+1}. {t}" for i, t in enumerate(exp_list))

    summary = _build_report_summary(report)

    prompt = (
        "你是标书分析专家。下面是一份标书的分析结果和系统的审核标准库。\n"
        "请从标准库中选出对【当前这份标书】最重要的 3~5 条标准（宁缺毋滥，无相关的可以少选或不选）。\n"
        "每条选中的标准都应作为隐藏应标要求提示用户注意。\n\n"
        f"{summary}\n\n"
        f"【审核标准库】（共 {len(exp_list)} 条，每次分析都应逐条核验）\n{exp_text}\n\n"
        "请以 JSON 数组格式输出选中的经验，每个元素包含经验编号和重要性理由：\n"
        '[{"index": 编号, "reason": "为什么这条经验对当前标书重要（≤40字）"}]\n'
        "不要选编号。若无相关经验，输出空数组 []。"
    )

    try:
        text = llm.complete(prompt, tier="tier2")
    except Exception as e:
        logger.warning("LLM 经验选择调用失败: %s", e)
        return []

    # 解析 LLM 返回的 JSON
    try:
        m = re.search(r'```(?:json)?\s*(\[.*?\])\s*```', text, re.DOTALL)
        data = json.loads(m.group(1) if m else text)
    except (json.JSONDecodeError, TypeError):
        logger.warning("LLM 经验选择输出无法解析为 JSON: %s", text[:300])
        return []

    if not isinstance(data, list):
        return []

    result: list[tuple[str, str]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        idx = item.get("index", item.get("idx", 0))
        reason = item.get("reason", "")
        if isinstance(idx, int) and 1 <= idx <= len(exp_list):
            result.append((exp_list[idx - 1], reason))
    return result


def _bigrams(text: str) -> set[str]:
    return {text[i:i+2] for i in range(len(text)-1)}


def _already_covered(requirement: str, found_dims: list[DimensionFinding]) -> bool:
    req_bi = _bigrams(requirement)
    if not req_bi:
        return False
    for dim in found_dims:
        dim_text = dim.value + " " + " ".join(e.verbatim_quote for e in dim.evidence)
        dim_bi = _bigrams(dim_text)
        overlap = len(req_bi & dim_bi) / len(req_bi)
        if overlap > 0.12:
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


def _experience_to_finding(exp_text: str, reason: str) -> DimensionFinding:
    """将 LLM 选中的重要经验转为隐藏应标要求。"""
    snippet = exp_text[:200]
    return DimensionFinding(
        dimension_id=f"H_exp_{hash(snippet) % 99999:05d}",
        dimension_name=f"[经验提示] {snippet[:40]}...",
        category="经验",
        found=True,
        value=reason,
        suggestion=snippet,
        requirement_type="信息性",
        evidence=[Evidence(page=0, verbatim_quote=snippet, chunk_id="experience")],
        hidden=True,
        confidence=0.7,
        risk_flag="失分风险",
    )
