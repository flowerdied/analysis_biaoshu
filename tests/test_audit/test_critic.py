from bidagent.audit.critic import verify_evidence, audit_report
from bidagent.llm.client import FakeLLMClient
from bidagent.models import Chunk, DimensionFinding, Evidence, Report, DimensionSpec

def test_verify_evidence_flags_hallucinated_quote():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万元整")
    f = DimensionFinding(dimension_id="D2", dimension_name="x", category="x", found=True, value="100",
                         evidence=[Evidence(page=1, verbatim_quote="臆造的引用文字", chunk_id="c1")])
    bad = verify_evidence([f], {"c1": chunk})
    assert ("D2", "臆造的引用文字") in [(b[0], b[1]) for b in bad]

def test_verify_evidence_passes_real_quote():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万元整")
    f = DimensionFinding(dimension_id="D2", dimension_name="x", category="x", found=True, value="100",
                         evidence=[Evidence(page=1, verbatim_quote="限价 100 万元整", chunk_id="c1")])
    assert verify_evidence([f], {"c1": chunk}) == []

def test_audit_report_drops_unverified_and_llm_fills_missing():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="保证金 50 万元")
    f = DimensionFinding(dimension_id="D8", dimension_name="保证金", category="商务", found=True, value="50",
                         evidence=[Evidence(page=1, verbatim_quote="不存在的引用", chunk_id="c1")],
                         confidence=0.9)
    dim = DimensionSpec(id="D8", name="保证金", category="商务", requirement_type="实质性",
                        find_hints=["保证金"], locate_in=["投标人须知"])
    report = Report(doc_id="d", dimensions=[f], missing_dimensions=[], conflicts=[])
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: rm(dimension_id="D8", dimension_name="保证金",
                                                       category="商务", found=True, value="50万元",
                                                       evidence=[Evidence(page=1, verbatim_quote="保证金 50 万元", chunk_id="c1")],
                                                       confidence=0.8)
    out = audit_report(report, [chunk], [dim], llm)
    # 被核验证伪的 finding 经 LLM 复查后修正,quote 变为真实子串
    d8 = next(d for d in out.dimensions if d.dimension_id == "D8")
    assert "保证金 50 万元" in d8.evidence[0].verbatim_quote

def test_found_false_passes_through_no_llm():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="无关内容")
    f = DimensionFinding(dimension_id="D9", dimension_name="投标有效期", category="商务", found=False)
    report = Report(doc_id="d", dimensions=[f], missing_dimensions=[], conflicts=[])
    llm = FakeLLMClient()  # no handler — must NOT be called
    out = audit_report(report, [chunk], [], llm)
    assert out.dimensions[0].found is False
    assert llm.extract_calls == []  # no recheck for found=False

def test_recheck_failure_keeps_original_demoted():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="保证金 50 万元")
    f = DimensionFinding(dimension_id="D8", dimension_name="保证金", category="商务", found=True, value="50",
                         evidence=[Evidence(page=1, verbatim_quote="假引用", chunk_id="c1")], confidence=0.9)
    report = Report(doc_id="d", dimensions=[f], missing_dimensions=[], conflicts=[])
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: (_ for _ in ()).throw(RuntimeError("tier3 down"))
    out = audit_report(report, [chunk], [], llm)
    d8 = out.dimensions[0]
    assert d8.confidence == 0.3          # demoted, not crashed
    assert d8.evidence[0].verbatim_quote == "假引用"  # original kept

def test_recheck_still_bad_keeps_original_demoted():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="保证金 50 万元")
    f = DimensionFinding(dimension_id="D8", dimension_name="保证金", category="商务", found=True, value="50",
                         evidence=[Evidence(page=1, verbatim_quote="假引用", chunk_id="c1")], confidence=0.9)
    report = Report(doc_id="d", dimensions=[f], missing_dimensions=[], conflicts=[])
    llm = FakeLLMClient()
    # recheck returns ANOTHER hallucination
    llm.extract_handler = lambda prompt, rm, tier: rm(dimension_id="D8", dimension_name="保证金",
        category="商务", found=True, value="50",
        evidence=[Evidence(page=1, verbatim_quote="又一个假引用", chunk_id="c1")], confidence=0.8)
    out = audit_report(report, [chunk], [], llm)
    d8 = out.dimensions[0]
    assert d8.confidence == 0.3                                  # demoted — second hallucination not trusted
    assert d8.evidence[0].verbatim_quote == "假引用"             # original kept

def test_routing_scopes_recheck_corpus():
    # only the routed chunk for D8 should appear in the recheck prompt
    c1 = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="保证金 50 万元")
    c2 = Chunk(id="c2", doc_id="d", page_start=2, page_end=2, content="完全无关的另一页内容")
    f = DimensionFinding(dimension_id="D8", dimension_name="保证金", category="商务", found=True, value="50",
                         evidence=[Evidence(page=1, verbatim_quote="假引用", chunk_id="c1")], confidence=0.9)
    report = Report(doc_id="d", dimensions=[f], missing_dimensions=[], conflicts=[])
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: rm(dimension_id="D8", dimension_name="保证金",
        category="商务", found=True, value="50",
        evidence=[Evidence(page=1, verbatim_quote="保证金 50 万元", chunk_id="c1")], confidence=0.8)
    audit_report(report, [c1, c2], [], llm, routing={"D8": ["c1"]})
    sent_prompt = llm.extract_calls[0][0]
    assert "保证金 50 万元" in sent_prompt
    assert "完全无关的另一页内容" not in sent_prompt  # c2 excluded by routing
