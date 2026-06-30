"""经验合成器：从分析报告和用户反馈中提炼可复用的分析经验。

每条经验是一个中文文本片段，存入 ChromaDB 向量库后供后续分析检索参考。
"""

import json
import logging
import re

from bidagent.models import Report, Feedback, CandidatePattern
from bidagent.llm.client import LLMClient

logger = logging.getLogger(__name__)

_EXPERIENCE_PROMPT_HEADER = (
    "你是标书分析复盘专家。请从下面的分析结果/用户反馈中，提炼出【可复用的通用分析经验】。\n"
    "每条经验一句话（≤80字），描述：什么情况下容易漏/错什么维度，应该注意哪些信号。\n"
    "请以 JSON 字符串数组格式输出，每个元素是一条经验文本。\n"
    "无经验可提炼时输出空数组 []。\n\n"
)


def _parse_experience_list(text: str) -> list[str]:
    """从 LLM 响应中解析经验文本列表。支持 JSON 数组和逐行格式。"""
    experiences: list[str] = []

    # 1) JSON 数组
    try:
        m = re.search(r'```(?:json)?\s*(\[.*?\])\s*```', text, re.DOTALL)
        data = json.loads(m.group(1) if m else text)
        if isinstance(data, list):
            for item in data:
                if isinstance(item, str) and len(item.strip()) >= 4:
                    experiences.append(item.strip())
            if experiences:
                return experiences
    except (json.JSONDecodeError, TypeError):
        pass

    # 2) 逐行回退：- xxx 或 1. xxx
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # 去掉前导的 - 1. • 等
        cleaned = re.sub(r'^[\d]+[\.\)、]?\s*|^[-•*]\s*', '', line).strip()
        if len(cleaned) >= 4:
            experiences.append(cleaned)

    return experiences


def synthesize_from_report(report: Report, llm: LLMClient) -> list[str]:
    """分析完成后：从完整报告中提炼通用分析经验。

    输入：分析报告（含命中的维度、遗漏的维度、冲突等）
    输出：经验文本列表，每条描述一个可复用的分析信号
    """
    # 构建报告摘要（限制长度，避免超出 token 限制）
    hit_summary = []
    for d in report.dimensions:
        if d.found and d.confidence >= 0.5:
            val = d.value[:60] if d.value else "(无内容)"
            hit_summary.append(f"- [{d.dimension_id}] {d.dimension_name}: {val} (置信度{d.confidence:.0%})")
    hit_text = "\n".join(hit_summary[:30]) or "(无命中维度)"

    missing_text = ", ".join(report.missing_dimensions) if report.missing_dimensions else "(无遗漏)"

    conflict_text = ""
    if report.conflicts:
        conflict_text = "\n".join(
            f"- {c.dimension_id}: {c.description[:80]}" for c in report.conflicts[:5]
        )
    else:
        conflict_text = "(无冲突)"

    prompt = (
        _EXPERIENCE_PROMPT_HEADER +
        "=== 分析报告 ===\n"
        f"文档: {report.doc_id}\n\n"
        f"已命中维度（高置信度）:\n{hit_text}\n\n"
        f"系统检测到的遗漏维度:\n{missing_text}\n\n"
        f"冲突（同一维度多处不一致）:\n{conflict_text}\n\n"
        "请总结：1) 哪些维度容易被漏掉？常见信号是什么？ 2) 哪些章节容易出现冲突？ 3) 有什么可改进提取策略的经验？"
    )

    try:
        text = llm.complete(prompt, tier="tier2")
        exps = _parse_experience_list(text)
        if exps:
            logger.info("从分析报告中合成 %d 条经验", len(exps))
        else:
            logger.info("分析报告未产生新经验")
        return exps
    except Exception as e:
        logger.warning("分析经验合成失败: %s", e)
        return []


def synthesize_from_feedback(
    feedback: Feedback, patterns: list[CandidatePattern], llm: LLMClient
) -> list[str]:
    """反馈提交后：从用户反馈和候选模式中提炼分析经验。

    输入：用户反馈（错误的维度 + 遗漏的维度）+ LLM 提炼的候选模式
    输出：经验文本列表
    """
    missed_text = ", ".join(feedback.missed_dimensions) if feedback.missed_dimensions else "(无)"
    wrong_text = ", ".join(feedback.wrong_dimensions) if feedback.wrong_dimensions else "(无)"
    patterns_text = ""
    if patterns:
        patterns_text = "\n".join(
            f"- {p.dimension_name}: hints={p.find_hints}, locate={p.locate_in}, reason={p.reason}"
            for p in patterns[:10]
        )
    else:
        patterns_text = "(未提炼出新候选模式)"

    prompt = (
        _EXPERIENCE_PROMPT_HEADER +
        "=== 用户反馈 ===\n"
        f"用户标记为错误的维度: {wrong_text}\n"
        f"用户反馈遗漏的维度: {missed_text}\n"
        f"原始反馈: {feedback.raw}\n\n"
        f"LLM 提炼的候选模式:\n{patterns_text}\n\n"
        "请总结：1) 这些反馈揭示了哪些系统性的漏维/错维规律？ 2) 未来分析类似标书时应注意什么？"
    )

    try:
        text = llm.complete(prompt, tier="tier2")
        exps = _parse_experience_list(text)
        if exps:
            logger.info("从用户反馈中合成 %d 条经验", len(exps))
        else:
            logger.info("用户反馈未产生新经验")
        return exps
    except Exception as e:
        logger.warning("反馈经验合成失败: %s", e)
        return []
