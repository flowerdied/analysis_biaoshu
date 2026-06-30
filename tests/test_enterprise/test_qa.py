from bidagent.audit.qa_generator import generate_qa_advice
from bidagent.llm.client import FakeLLMClient
from bidagent.models import AuditReport, AuditMatch, EnterpriseCapability


def test_generate_qa_advice_no_problems():
    r = AuditReport(tender_doc_id="t1", matches=[], capabilities=[])
    llm = FakeLLMClient()
    out = generate_qa_advice(r, llm)
    assert "未发现" in out or "✅" in out


def test_generate_qa_advice_with_problems_calls_llm():
    cap = EnterpriseCapability(type="资质", name="x", detail="y")
    m = AuditMatch(
        requirement_id="D1", requirement_text="需一级资质", requirement_type="实质性",
        matched=False, level="不满足", gap="企业只有二级资质", risk_flag="废标风险",
        score=0.0,
    )
    r = AuditReport(tender_doc_id="t1", matches=[m], capabilities=[cap],
                    fatal_count=1)
    llm = FakeLLMClient()
    llm.complete_handler = lambda prompt, tier: "建议:与具备一级资质的联合体合作。"
    out = generate_qa_advice(r, llm)
    assert "联合体" in out
    assert llm.complete_calls  # 确认调了 LLM


def test_generate_qa_advice_fallback_on_error():
    m = AuditMatch(
        requirement_id="D1", requirement_text="需一级", requirement_type="实质性",
        matched=False, level="不满足", gap="缺资质", risk_flag="废标风险", score=0.0,
    )
    r = AuditReport(tender_doc_id="t1", matches=[m], capabilities=[], fatal_count=1)
    llm = FakeLLMClient()
    llm.complete_handler = lambda prompt, tier: (_ for _ in ()).throw(RuntimeError("API down"))
    out = generate_qa_advice(r, llm)
    assert "失败" in out  # 降级消息
