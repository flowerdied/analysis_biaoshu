from bidagent.memory.feedback_store import extract_candidate_patterns
from bidagent.llm.client import FakeLLMClient
from bidagent.models import CandidatePattern, Feedback

def test_extract_patterns_uses_llm_tier3():
    llm = FakeLLMClient()
    canned = CandidatePattern(dimension_name="履约保证金", find_hints=["履约保证金"],
                              locate_in=["合同条款"], reason="反馈常漏此维度")
    # extract 返回多个:用一个包装 list 的 model
    llm.extract_handler = lambda prompt, rm, tier: rm(patterns=[canned])
    fb = Feedback(doc_id="d", missed_dimensions=["履约保证金未提取"], wrong_dimensions=[], raw="raw")
    out = extract_candidate_patterns(fb, llm)
    assert len(out) == 1
    assert out[0].dimension_name == "履约保证金"
    assert llm.extract_calls[0][2] == "tier3"

def test_extract_empty_patterns():
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: rm(patterns=[])
    fb = Feedback(doc_id="d", missed_dimensions=[], wrong_dimensions=[], raw="")
    assert extract_candidate_patterns(fb, llm) == []

def test_extract_isolates_failure():
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: (_ for _ in ()).throw(RuntimeError("tier3 down"))
    fb = Feedback(doc_id="d", missed_dimensions=["x"], wrong_dimensions=[], raw="r")
    assert extract_candidate_patterns(fb, llm) == []   # no crash — returns []

def test_extract_prompt_includes_feedback():
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: rm(patterns=[])
    fb = Feedback(doc_id="d", missed_dimensions=["履约保证金漏了"], wrong_dimensions=[], raw="用户备注")
    extract_candidate_patterns(fb, llm)
    sent = llm.extract_calls[0][0]
    assert "履约保证金漏了" in sent and "用户备注" in sent
