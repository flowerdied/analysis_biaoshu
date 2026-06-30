from bidagent.extraction.extractor import extract_from_chunks, build_prompt
from bidagent.extraction.router import chunk_map
from bidagent.llm.client import FakeLLMClient
from bidagent.models import Chunk, DimensionSpec, DimensionFinding, Evidence

def _dim():
    return DimensionSpec(id="D2", name="最高限价", category="价格", requirement_type="实质性",
                         find_hints=["限价"], locate_in=["报价要求"])

def test_build_prompt_contains_dimension_and_chunk():
    d = _dim()
    c = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万")
    p = build_prompt(d, c)
    assert "最高限价" in p and "限价 100 万" in p and "页码" in p

def test_extract_uses_llm_and_tags_dimension():
    d = _dim()
    c = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万")
    llm = FakeLLMClient()
    canned = DimensionFinding(dimension_id="D2", dimension_name="最高限价", category="价格",
                              found=True, value="100 万元", requirement_type="实质性",
                              evidence=[Evidence(page=1, verbatim_quote="限价 100 万", chunk_id="c1")],
                              confidence=0.9, risk_flag="废标风险")
    llm.extract_handler = lambda prompt, rm, tier: canned
    findings, _ = extract_from_chunks({"D2": ["c1"]}, chunk_map([c]), [d], llm)
    assert len(findings) == 1
    assert findings[0].value == "100 万元"
    assert llm.extract_calls and llm.extract_calls[0][2] == "tier2"

def test_extract_backfills_evidence_when_llm_omits():
    d = _dim()
    c = Chunk(id="c1", doc_id="d", page_start=7, page_end=7, content="限价 100 万")
    llm = FakeLLMClient()
    canned = DimensionFinding(dimension_id="D2", dimension_name="最高限价", category="价格",
        found=True, value="100 万元",
        evidence=[Evidence(page=0, verbatim_quote="限价 100 万", chunk_id="")])  # LLM omitted page/chunk_id
    llm.extract_handler = lambda prompt, rm, tier: canned
    findings, _ = extract_from_chunks({"D2": ["c1"]}, chunk_map([c]), [d], llm)
    ev = findings[0].evidence[0]
    assert ev.page == 7 and ev.chunk_id == "c1"   # backfilled from chunk

def test_extract_isolates_per_chunk_error():
    d = _dim()
    c1 = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万")
    c2 = Chunk(id="c2", doc_id="d", page_start=2, page_end=2, content="限价 200 万")
    llm = FakeLLMClient()
    def handler(prompt, rm, tier):
        if "200 万" in prompt:
            raise RuntimeError("simulated LLM failure")
        return DimensionFinding(dimension_id="D2", dimension_name="最高限价", category="价格",
            found=True, value="100 万元",
            evidence=[Evidence(page=1, verbatim_quote="限价 100 万", chunk_id="c1")])
    llm.extract_handler = handler
    findings, _ = extract_from_chunks({"D2": ["c1", "c2"]}, chunk_map([c1, c2]), [d], llm)
    assert len(findings) == 2                      # both chunks produce a finding (no abort)
    found = [f for f in findings if f.found]
    not_found = [f for f in findings if not f.found]
    assert len(found) == 1 and len(not_found) == 1  # c1 extracted, c2 isolated → found=False
