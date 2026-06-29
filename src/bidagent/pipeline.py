import logging
from pathlib import Path
from bidagent.models import Report, DimensionFinding
from bidagent.llm.client import LLMClient
from bidagent.config import DB_PATH
from bidagent.parsing.router import parse_file
from bidagent.parsing.chunker import split_chunks
from bidagent.schema.dimension_lib import load_dimensions
from bidagent.memory.relational_store import load_approved_dimensions
from bidagent.extraction.router import route_chunks_to_dimensions, chunk_map
from bidagent.extraction.extractor import extract_from_chunks
from bidagent.extraction.reducer import reduce_findings
from bidagent.audit.critic import audit_report

logger = logging.getLogger(__name__)

def analyze(
    paths: list[str],
    llm: LLMClient,
    *,
    enable_ocr: bool = False,
    db_path: str = DB_PATH,
) -> Report:
    # 1) 解析所有文件 → chunks(带页码/章节)。单个文件解析失败不影响其余。
    all_chunks = []
    names: list[str] = []
    for i, path in enumerate(paths):
        doc_id = f"doc{i}"
        try:
            chunks = parse_file(path, doc_id, enable_ocr=enable_ocr)
        except Exception as e:  # 隔离:一个坏文件不拖垮整批
            logger.warning("解析失败,跳过 %s: %s", path, e)
            continue
        logger.info("解析 %s → %d chunks", Path(path).name, len(chunks))
        all_chunks.extend(chunks)
        names.append(Path(path).name)
    all_chunks = split_chunks(all_chunks)
    logger.info("合计 %d chunks(切分后)", len(all_chunks))

    # 2) 维度库 = YAML 种子 + 人工审查通过项
    dimensions = load_dimensions(extra=load_approved_dimensions(db_path))

    # 3) Tier1 路由:维度 ↔ chunk
    routing = route_chunks_to_dimensions(all_chunks, dimensions)

    # 4) Tier2 提取(map)→ 归并去重 + 冲突(reduce)
    findings = extract_from_chunks(routing, chunk_map(all_chunks), dimensions, llm)
    merged, conflicts = reduce_findings(findings)
    logger.info("提取 %d 条 finding → 归并 %d 维度, %d 冲突", len(findings), len(merged), len(conflicts))

    # 5) 未命中任何 chunk 的维度 → 视为缺失
    missing = [d.id for d in dimensions if not routing.get(d.id)]
    report = Report(
        doc_id=",".join(names) if names else ",".join(f"doc{i}" for i in range(len(paths))),
        dimensions=merged, missing_dimensions=missing, conflicts=conflicts,
    )
    # 6) Critic 审计(传 routing 把复查语料限定到相关 chunk,省 token)
    report = audit_report(report, all_chunks, dimensions, llm, routing=routing)
    return report
