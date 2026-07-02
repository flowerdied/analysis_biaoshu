import json
import logging
import re
from bidagent.models import Feedback, CandidatePattern, PatternList
from bidagent.llm.client import LLMClient

logger = logging.getLogger(__name__)


def _parse_patterns_from_text(text: str) -> list[CandidatePattern]:
    """尝试从 LLM 自由文本中解析 CandidatePattern 列表。
    优先尝试 JSON 解析，失败则用正则兜底。"""
    patterns: list[CandidatePattern] = []

    # 1) 尝试解析 JSON 数组
    try:
        # 提取 JSON 块（```json ... ``` 或裸 JSON 数组）
        m = re.search(r'```(?:json)?\s*(\[.*?\])\s*```', text, re.DOTALL)
        if m:
            data = json.loads(m.group(1))
        else:
            # 尝试直接解析整段文本
            data = json.loads(text)
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict) and 'dimension_name' in item:
                    patterns.append(CandidatePattern(
                        dimension_name=item.get('dimension_name', ''),
                        find_hints=item.get('find_hints', []),
                        locate_in=item.get('locate_in', []),
                        reason=item.get('reason', ''),
                    ))
        if patterns:
            logger.info("从 JSON 解析到 %d 条候选模式", len(patterns))
            return patterns
    except (json.JSONDecodeError, TypeError):
        pass

    # 2) 正则兜底：匹配 "standard" 或 "当...应..." 格式（经验知识格式）
    for m in re.finditer(r'(?:standard|当)[:：]?\s*(当[^,]*，\s*应[^。\n]*[。]?)', text, re.IGNORECASE):
        standard_text = m.group(1)
        if standard_text not in [p.dimension_name for p in patterns]:
            patterns.append(CandidatePattern(
                dimension_name=standard_text,
                find_hints=[],
                locate_in=[],
                reason="经验知识: " + standard_text[:80],
            ))
    if patterns:
        logger.info("从'当...应...'格式解析到 %d 条经验知识", len(patterns))
        return patterns

    # 3) 正则兜底：匹配 "dimension_name: ..." 块
    blocks = re.split(r'\n(?=\d+\.|•|- |\*\*)', text)
    for block in blocks:
        name_m = re.search(r'(?:dimension_name|维度名|候选规律)[:：]\s*(.+?)(?:\n|$)', block)
        if not name_m:
            # 也匹配 "1. **xxx**" 格式
            name_m = re.search(r'(?:\d+\.|•|- )\*{0,2}(.+?)\*{0,2}(?:\n|$)', block)
        if name_m:
            name = name_m.group(1).strip()
            hints_m = re.search(r'(?:find_hints|标志词|关键词)[:：]\s*(.+?)(?:\n|$)', block)
            hints = [h.strip() for h in hints_m.group(1).split(',')] if hints_m else []
            locate_m = re.search(r'(?:locate_in|定位|章节)[:：]\s*(.+?)(?:\n|$)', block)
            locate = [l.strip() for l in locate_m.group(1).split(',')] if locate_m else []
            reason_m = re.search(r'(?:reason|理由|原因)[:：]\s*(.+?)(?:\n|$)', block)
            reason = reason_m.group(1).strip() if reason_m else ''
            patterns.append(CandidatePattern(
                dimension_name=name,
                find_hints=hints,
                locate_in=locate,
                reason=reason,
            ))
    if patterns:
        logger.info("从正则解析到 %d 条候选模式", len(patterns))
    return patterns


def extract_candidate_patterns(feedback: Feedback, llm: LLMClient) -> list[CandidatePattern]:
    """把用户反馈提炼成候选规律（不落库 —— 落库由 Task 22 的人工审查 gate 决定）。"""
    missed = "; ".join(feedback.missed_dimensions) or "(无)"
    wrong = "; ".join(feedback.wrong_dimensions) or "(无)"
    prompt = (
        "你是招标分析复盘专家。下面是用户对一份标书分析结果的反馈（漏掉的/错误的维度）。\n"
        "请把反馈提炼成【可复用的候选规律】，每条给出：dimension_name（维度名）、"
        "find_hints（典型标志词列表）、locate_in（应在哪些章节/表类型找）、reason（为何重要）。\n"
        "此外，请把反馈提炼成可复用的经验知识，每条格式为\"当[情况/条件],应[怎么做/要求]\"。\n"
        "同时给出来源(source)、分类(category)、标签(tags)。\n"
        "只输出确有规律的内容，不要臆造。\n\n"
        f"漏掉的维度: {missed}\n"
        f"错误的维度: {wrong}\n"
        f"原始反馈: {feedback.raw}\n"
    )

    # 查经验库：将历史相似反馈经验注入 prompt
    try:
        from bidagent.memory.vector_store import ExperienceStore
        from bidagent.config import VECTOR_DIR
        exp_store = ExperienceStore(VECTOR_DIR)
        query = f"{missed} {wrong} {feedback.raw[:200]}"
        tips = exp_store.query_experience(query, k=3)
        if tips:
            prompt += "\n\n【审核标准（强制执行，逐条核验）】\n" + "\n".join(f"- {t}" for t in tips) + "\n你必须逐条核验以上标准，判断反馈中涉及的维度是否与这些标准相关。"
    except Exception:
        logger.debug("经验库查询失败(已忽略)", exc_info=True)

    # 路径 1：结构化提取（instructor / tool-calling）
    try:
        result = llm.extract(prompt, PatternList, tier="tier3")
        if result.patterns:
            logger.info("结构化提取成功，获得 %d 条候选模式", len(result.patterns))
            return result.patterns
        else:
            logger.info("结构化提取返回空列表，尝试 complete() 兜底")
    except Exception as e:
        logger.warning("结构化提取异常，尝试 complete() 兜底: %s", e)

    # 路径 2：兜底 —— 用 complete() 获取自由文本再解析
    try:
        fallback_prompt = prompt + (
            "\n\n请以 JSON 数组格式输出候选规律，每个元素包含 dimension_name、find_hints、locate_in、reason：\n"
            '[{"dimension_name": "...", "find_hints": [...], "locate_in": [...], "reason": "..."}]'
        )
        text = llm.complete(fallback_prompt, tier="tier3")
        logger.debug("complete() 返回文本 (%d 字符): %s", len(text), text[:500])
        patterns = _parse_patterns_from_text(text)
        if patterns:
            return patterns
    except Exception as e:
        logger.warning("complete() 兜底也失败: %s", e)

    logger.warning("未能从反馈中提炼出任何候选模式（结构化提取和兜底路径均无结果）")
    return []
