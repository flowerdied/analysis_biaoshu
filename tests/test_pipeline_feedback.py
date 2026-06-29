from bidagent.pipeline import apply_feedback
from bidagent.llm.client import FakeLLMClient
from bidagent.models import Feedback, CandidatePattern

def test_apply_feedback_returns_candidate_patterns():
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: rm(patterns=[
        CandidatePattern(dimension_name="履约保证金", find_hints=["履约保证金"],
                         locate_in=["合同条款"], reason="常漏")])
    fb = Feedback(doc_id="d", missed_dimensions=["履约保证金漏了"], wrong_dimensions=[], raw="")
    out = apply_feedback(fb, llm)
    assert len(out) == 1 and out[0].dimension_name == "履约保证金"
    assert llm.extract_calls[0][2] == "tier3"
