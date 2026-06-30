"""答疑生成器:对标书中企业不满足/部分满足的项,让 LLM 生成应对建议。"""
import logging
from bidagent.models import AuditMatch, AuditReport
from bidagent.llm.client import LLMClient

logger = logging.getLogger(__name__)


def generate_qa_advice(report: AuditReport, llm: LLMClient) -> str:
    """对审查报告中的不满足/部分满足项,生成答疑/补强建议。

    返回一段整合后的建议文本(追加到 AuditReport.qa_advice)。
    只对实质性不满足(废标风险)的项生成建议 —— 这些是必须处理的。
    """
    problems = [m for m in report.matches
                if m.risk_flag == "废标风险" and m.level in ("不满足", "部分满足")]

    if not problems:
        report.qa_advice = "✅ 未发现实质性废标风险项。"
        return report.qa_advice

    # 构建报告摘要给 LLM
    items = []
    for i, m in enumerate(problems[:8], 1):  # 最多8条(防 token 超限)
        items.append(
            f"{i}. 要求: {m.requirement_text}\n"
            f"   判定: {m.level} | 类型: {m.requirement_type} | 差距: {m.gap}"
        )

    prompt = (
        "你是投标咨询专家。下面是一份企业的自资质审查结果,有几项不满足标书要求(存在废标风险)。\n"
        "请针对每项,给出可操作的应对建议:如何补强(补资料/招人/借资质/联合体)、\n"
        "答辩时如何解释(如有)、是否建议放弃投标(如无法补强)。\n"
        "每条建议 ≤ 150 字,聚焦可操作步骤。\n\n"
        + "\n\n".join(items) + "\n\n"
        "请按编号逐条给出建议。"
    )

    try:
        advice = llm.complete(prompt, tier="tier2")
        report.qa_advice = advice.strip() or "(未生成建议)"
        logger.info("答疑生成完成(%d 项问题)", len(problems))
    except Exception as e:
        logger.warning("答疑生成失败: %s", e)
        report.qa_advice = f"(答疑生成失败: {e})"

    return report.qa_advice
