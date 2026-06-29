from bidagent.models import Chunk, DimensionFinding, DimensionSpec, Report
from bidagent.llm.client import LLMClient

def verify_evidence(
    findings: list[DimensionFinding], chunks_by_id: dict[str, Chunk]
) -> list[tuple[str, str]]:
    """确定性核验:每条 evidence 的 quote 必须是所属 chunk 内容的子串。返回伪证 (dim_id, quote)。"""
    bad: list[tuple[str, str]] = []
    for f in findings:
        for e in f.evidence:
            chunk = chunks_by_id.get(e.chunk_id)
            if chunk is None or _normalize(e.verbatim_quote) not in _normalize(chunk.content):
                bad.append((f.dimension_id, e.verbatim_quote))
    return bad

def _normalize(s: str) -> str:
    return "".join(s.split())

def audit_report(
    report: Report, chunks: list[Chunk], dimensions: list[DimensionSpec], llm: LLMClient
) -> Report:
    chunks_by_id = {c.id: c for c in chunks}
    dims_by_id = {d.id: d for d in dimensions}
    bad_quotes = set(verify_evidence(report.dimensions, chunks_by_id))

    new_dims: list[DimensionFinding] = []
    for f in report.dimensions:
        has_bad = any((f.dimension_id, e.verbatim_quote) in bad_quotes for e in f.evidence)
        if has_bad:
            # 反向查漏:让 LLM 在相关 chunk 上复查该维度是否真的存在
            rechecked = _llm_recheck(f, dims_by_id.get(f.dimension_id), chunks, llm)
            new_dims.append(rechecked)
        else:
            new_dims.append(f)
    report.dimensions = new_dims
    return report

def _llm_recheck(
    f: DimensionFinding, dim: DimensionSpec | None, chunks: list[Chunk], llm: LLMClient
) -> DimensionFinding:
    corpus = "\n\n".join(f"[页{c.page_start} chunk={c.id}] {c.content}" for c in chunks)
    dim = dim or DimensionSpec(id=f.dimension_id, name=f.dimension_name, category=f.category)
    prompt = (
        f"反向查漏:请确认下面标书中【是否】提到了维度【{dim.name}】。"
        f"若提到,found=true,给出精确子串引用(verbatim_quote)、页码、chunk_id;若确实没提到,found=false。\n\n"
        f"{corpus}\n\n"
        f"dimension_id={dim.id},dimension_name={dim.name},category={dim.category}。"
    )
    out = llm.extract(prompt, DimensionFinding, tier="tier3")
    out.dimension_id = dim.id
    return out
