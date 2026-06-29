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
    findings = extract_from_chunks({"D2": ["c1"]}, chunk_map([c]), [d], llm)
    assert len(findings) == 1
    assert findings[0].value == "100 万元"
    assert llm.extract_calls and llm.extract_calls[0][2] == "tier2"
