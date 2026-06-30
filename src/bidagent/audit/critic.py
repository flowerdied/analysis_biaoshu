import logging
import unicodedata
from bidagent.models import Chunk, DimensionFinding, DimensionSpec, Report
from bidagent.llm.client import LLMClient

logger = logging.getLogger(__name__)

def _normalize(s: str) -> str:
    # NFKC collapses full-width/half-width variants (１００→100, Ａ→A); then drop all whitespace
    return "".join(unicodedata.normalize("NFKC", s).split())

def verify_evidence(
    findings: list[DimensionFinding], chunks_by_id: dict[str, Chunk]
) -> list[tuple[str, str]]:
    """确定性核验:每条 evidence 的 quote 必须是所属 chunk 内容(归一化后)的子串。返回伪证 (dim_id, quote)。"""
    bad: list[tuple[str, str]] = []
    for f in findings:
        for e in f.evidence:
            chunk = chunks_by_id.get(e.chunk_id)
            if chunk is None or _normalize(e.verbatim_quote) not in _normalize(chunk.content):
                bad.append((f.dimension_id, e.verbatim_quote))
    return bad

def audit_report(
    report: Report,
    chunks: list[Chunk],
    dimensions: list[DimensionSpec],
    llm: LLMClient,
    *,
    routing: dict[str, list[str]] | None = None,
) -> Report:
    """证据核验 + 反向复查。routing(dim_id->[chunk_id]) 可选,用于把复查语料限定到该维度的相关 chunk(省 token)。"""
    chunks_by_id = {c.id: c for c in chunks}
    dims_by_id = {d.id: d for d in dimensions}
    bad_set = set(verify_evidence(report.dimensions, chunks_by_id))

    new_dims: list[DimensionFinding] = []
    for f in report.dimensions:
        has_bad = any((f.dimension_id, e.verbatim_quote) in bad_set for e in f.evidence)
        if has_bad:
            relevant = _relevant_chunks(f.dimension_id, chunks, routing)
            new_dims.append(_llm_recheck(f, dims_by_id.get(f.dimension_id), relevant, chunks_by_id, llm))
        else:
            # NOTE: found=False / 无 evidence 的 finding 直接放行。对"完全没找到的维度"做反向查漏
            # (aggressive_omit_check)是 Task 19 的 seam,本层只做"证据证伪 + 复查",不在此处理。
            new_dims.append(f)
    report.dimensions = new_dims
    return report

def _relevant_chunks(dim_id: str, all_chunks: list[Chunk], routing) -> list[Chunk]:
    """把复查语料限定到该维度路由到的 chunk;无 routing 或为空则回退到全部。"""
    if not routing:
        return all_chunks
    wanted = set(routing.get(dim_id) or [])
    scoped = [c for c in all_chunks if c.id in wanted]
    return scoped or all_chunks

def _llm_recheck(
    f: DimensionFinding,
    dim: DimensionSpec | None,
    relevant_chunks: list[Chunk],
    chunks_by_id: dict[str, Chunk],
    llm: LLMClient,
) -> DimensionFinding:
    dim = dim or DimensionSpec(id=f.dimension_id, name=f.dimension_name, category=f.category)
    corpus = "\n\n".join(f"[页{c.page_start} chunk={c.id}] {c.content}" for c in relevant_chunks)
    hints = " / ".join(dim.find_hints) or "(无)"
    locate = " / ".join(dim.locate_in) or "(无)"
    prompt = (
        f"反向查漏:请确认下面标书中【是否】提到了维度【{dim.name}】。"
        f"线索词:{hints};常出现章节:{locate}。"
        f"若提到,found=true,给出精确子串引用(verbatim_quote,必须是原文逐字)、页码、chunk_id;"
        f"若确实没提到,found=false。\n\n"
        f"{corpus}\n\n"
        f"dimension_id={dim.id},dimension_name={dim.name},category={dim.category}。"
    )
    try:
        out = llm.extract(prompt, DimensionFinding, tier="tier3")
    except Exception as e:  # 隔离单次复查失败,不要让整个 audit 崩
        logger.warning("tier3 recheck failed dim=%s: %s", f.dimension_id, e)
        return _demoted(f)
    out.dimension_id = dim.id
    out.dimension_name = dim.name
    out.category = dim.category
    out.requirement_type = dim.requirement_type  # dimension-level attribute; overwrite LLM's
    # 回填溯源元数据：与 extractor.py 保持一致，保证页码/chunk_id 可靠
    for _e in out.evidence:
        if not _e.chunk_id:
            _e.chunk_id = f.chunk_id if hasattr(f, 'chunk_id') else ""
        ref_chunk = chunks_by_id.get(_e.chunk_id)
        if ref_chunk:
            if not _e.section_path and ref_chunk.section_path:
                _e.section_path = ref_chunk.section_path
            if _e.page <= 0:
                if ref_chunk.page_start >= 1:
                    _e.page = ref_chunk.page_start
                else:
                    import re
                    m = re.search(r'(\d+)$', _e.chunk_id)
                    if m:
                        _e.page = int(m.group(1))
    # 复查结果也要再核验一次;若仍出现伪证,保留原 finding(降置信)而非放行臆造
    if verify_evidence([out], chunks_by_id):
        logger.warning("tier3 recheck for dim=%s still unverifiable; keeping original", f.dimension_id)
        return _demoted(f)
    return out

def _demoted(f: DimensionFinding) -> DimensionFinding:
    out = f.model_copy(deep=True)
    out.confidence = min(f.confidence, 0.3)
    return out
