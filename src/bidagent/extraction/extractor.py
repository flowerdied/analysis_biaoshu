import logging

from bidagent.models import Chunk, DimensionSpec, DimensionFinding
from bidagent.llm.client import LLMClient

logger = logging.getLogger(__name__)

def build_prompt(dim: DimensionSpec, chunk: Chunk) -> str:
    return (
        f"你是招标文件分析专家。请从下面这一段标书内容中,提取维度【{dim.name}】的要求。\n"
        f"维度说明:{dim.description or '(无)'}\n"
        f"该维度属【{dim.requirement_type}】要求。\n\n"
        f"标书内容(页码 {chunk.page_start}-{chunk.page_end},章节「{chunk.section_path or '未知'}」):\n"
        f"\"\"\"\n{chunk.content}\n\"\"\"\n\n"
        f"要求:\n"
        f"1) 若该段提到了本维度,found=true。value 用【一句话】提炼该维度在本段的具体要求,只写关键事实(金额/期限/形式/比例/条件等),≤60字,严禁照搬原文整段、严禁把多句原文拼进 value。\n"
        f"   evidence 必须给出本段原文逐字引用(verbatim_quote)+页码(page={chunk.page_start})+chunk_id={chunk.id}。\n"
        f"2) 若未提到,found=false,value 与 evidence 留空。\n"
        f"3) verbatim_quote 必须是上面内容的精确子串(可含原文标点),不得改写或臆造。\n"
        f"4) dimension_id 填 {dim.id},dimension_name 填 {dim.name},category 填 {dim.category}。"
    )

def extract_from_chunks(
    routing: dict[str, list[str]],
    chunks_by_id: dict[str, Chunk],
    dimensions: list[DimensionSpec],
    llm: LLMClient,
) -> list[DimensionFinding]:
    dims_by_id = {d.id: d for d in dimensions}
    findings: list[DimensionFinding] = []
    for dim_id, chunk_ids in routing.items():
        dim = dims_by_id[dim_id]
        for cid in chunk_ids:
            chunk = chunks_by_id[cid]
            try:
                f = llm.extract(build_prompt(dim, chunk), DimensionFinding, tier="tier2")
            except Exception as e:  # isolate one bad chunk — don't abort the whole map
                logger.warning("tier2 extract failed dim=%s chunk=%s: %s", dim.id, chunk.id, e)
                findings.append(DimensionFinding(
                    dimension_id=dim.id,
                    dimension_name=dim.name,
                    category=dim.category,
                    found=False,
                    confidence=0.0,
                    requirement_type=dim.requirement_type,
                ))
                continue
            f.dimension_id = dim.id
            f.dimension_name = dim.name
            f.category = dim.category
            f.requirement_type = dim.requirement_type  # dimension-level attribute; overwrite LLM's
            for _e in f.evidence:  # 回填溯源元数据,保证页码/chunk_id 可靠
                if not _e.chunk_id:
                    _e.chunk_id = chunk.id
                if not _e.page:
                    _e.page = chunk.page_start
            findings.append(f)
    return findings
