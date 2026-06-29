from bidagent.models import Feedback, CandidatePattern, PatternList
from bidagent.llm.client import LLMClient

def extract_candidate_patterns(feedback: Feedback, llm: LLMClient) -> list[CandidatePattern]:
    prompt = (
        "你是招标分析复盘专家。下面是用户对一份标书分析结果的反馈(漏掉的/错误的维度)。\n"
        "请把反馈提炼成【可复用的候选规律】,每条给出:dimension_name(维度名)、"
        "find_hints(典型标志词列表)、locate_in(应在哪些章节/表类型找)、reason(为何重要)。\n"
        "只输出确有规律的内容,不要臆造。\n\n"
        f"漏掉的维度: {feedback.missed_dimensions}\n"
        f"错误的维度: {feedback.wrong_dimensions}\n"
        f"原始反馈: {feedback.raw}\n"
    )
    result = llm.extract(prompt, PatternList, tier="tier3")
    return result.patterns
