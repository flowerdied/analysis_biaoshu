import logging
import time
from typing import Callable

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
        f"1) 若该段提到了本维度,found=true。value 提炼该维度在本段的具体要求，完整描述所有关键信息（金额/期限/形式/比例/条件/规则等），不要遗漏细节。严禁照搬原文整段。\n"
        f"   evidence 必须给出本段原文逐字引用(verbatim_quote)+页码(page={chunk.page_start})+chunk_id={chunk.id}。\n"
        f"2) 若未提到,found=false,value 与 evidence 留空。\n"
        f"3) verbatim_quote 必须是上面内容的精确子串(可含原文标点),不得改写或臆造。\n"
        f"4) dimension_id 填 {dim.id},dimension_name 填 {dim.name},category 填 {dim.category}。"
    )

def _load_all_standards() -> list[str]:
    """读取 ChromaDB 中全部审核标准（用户已保存的）。"""
    try:
        from bidagent.memory.vector_store import ExperienceStore
        from bidagent.config import VECTOR_DIR
        exp_store = ExperienceStore(VECTOR_DIR)
        return exp_store.get_all_experiences()
    except Exception:
        logger.debug("审核标准加载失败(已忽略)", exc_info=True)
        return []
        return []


def extract_from_chunks(
    routing: dict[str, list[str]],
    chunks_by_id: dict[str, Chunk],
    dimensions: list[DimensionSpec],
    llm: LLMClient,
    *,
    progress_callback: Callable[[int, int, str], None] | None = None,
    max_retries: int = 2,
) -> tuple[list[DimensionFinding], list[str]]:
    """从路由分派的 chunk 中提取维度。

    返回 (findings, used_experiences) — used_experiences 是本次分析中实际注入 prompt 的经验文本（已去重）。

    progress_callback(current, total, label) — 每完成一次 LLM 提取就回调一次。
    max_retries: 单次提取失败后的重试次数（首次调用 + 重试 = 1 + max_retries 次机会）。
    """
    dims_by_id = {d.id: d for d in dimensions}
    findings: list[DimensionFinding] = []
    used_experiences: list[str] = []
    seen_tips: set[str] = set()  # 全局去重：同一条经验文本只注入一次

    # 预计算总调用次数用于进度上报
    total = sum(len(chunk_ids) for chunk_ids in routing.values())
    i = 0

    # 一次性加载全部审核标准（所有维度共享，不做过滤）
    all_standards = _load_all_standards()
    fresh_tips = [t for t in all_standards if t not in seen_tips and t.strip()]
    if fresh_tips:
        seen_tips.update(fresh_tips)
        used_experiences.extend(fresh_tips)

    for dim_id, chunk_ids in routing.items():
        dim = dims_by_id[dim_id]
        # 构建审核标准追加文本（全部标准，每个维度都带上）
        tips_suffix = ''
        if fresh_tips:
            tips_suffix = (
                '\n\n【审核标准（强制执行，逐条核验）】\n'
                + '\n'.join(f'- 标准{i+1}: {t}' for i, t in enumerate(fresh_tips))
                + '\n你必须逐条核验以上标准是否适用于本段内容。若适用，在 value 中明确记录核验结果；'
                '若发现触发标准中描述的风险模式，risk_flag 标记为废标风险或失分风险。'
            )

        for cid in chunk_ids:
            i += 1
            chunk = chunks_by_id[cid]
            label = f"{dim.name} ← {chunk.id}"
            if progress_callback:
                try:
                    progress_callback(i, total, label)
                except Exception:
                    logger.debug("进度回调异常(已忽略)", exc_info=True)

            prompt = build_prompt(dim, chunk) + tips_suffix

            # 带重试的提取
            f = None
            last_error = None
            for attempt in range(1 + max_retries):
                try:
                    f = llm.extract(prompt, DimensionFinding, tier="tier2")
                    break  # 成功则跳出重试循环
                except Exception as e:
                    last_error = e
                    if attempt < max_retries:
                        wait = 1.0 * (attempt + 1)  # 1s, 2s 递增退避
                        logger.warning(
                            "tier2 extract attempt %d/%d failed dim=%s chunk=%s: %s; retry in %.1fs",
                            attempt + 1, 1 + max_retries, dim.id, chunk.id, e, wait,
                        )
                        time.sleep(wait)
                    else:
                        logger.warning(
                            "tier2 extract failed after %d attempts dim=%s chunk=%s: %s",
                            1 + max_retries, dim.id, chunk.id, e,
                        )

            if f is None:
                # 所有重试均失败，填入占位 finding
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
                if not _e.section_path and chunk.section_path:
                    _e.section_path = chunk.section_path  # Word/Excel 用章节路径定位
                if _e.page <= 0:  # 显式检查：page=0 或负数视为无效
                    if chunk.page_start >= 1:
                        _e.page = chunk.page_start
                    else:
                        # chunk 本身无有效页码（如旧版 DOCX），从 chunk.id 提取序号
                        import re
                        m = re.search(r'(\d+)$', chunk.id)
                        _e.page = int(m.group(1)) if m else 1
            findings.append(f)
    return findings, used_experiences
