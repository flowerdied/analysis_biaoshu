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
        f"1) 若该段提到了本维度,found=true。value 用【一句话】提炼该维度在本段的具体要求,只写关键事实(金额/期限/形式/比例/条件等),≤60字,严禁照搬原文整段、严禁把多句原文拼进 value。\n"
        f"   evidence 必须给出本段原文逐字引用(verbatim_quote)+页码(page={chunk.page_start})+chunk_id={chunk.id}。\n"
        f"2) 若未提到,found=false,value 与 evidence 留空。\n"
        f"3) verbatim_quote 必须是上面内容的精确子串(可含原文标点),不得改写或臆造。\n"
        f"4) dimension_id 填 {dim.id},dimension_name 填 {dim.name},category 填 {dim.category}。"
    )

def _query_experience_tips(dim: DimensionSpec) -> list[str]:
    """查询经验库，返回该维度相关的历史经验提示（去重后）。"""
    try:
        from bidagent.memory.vector_store import ExperienceStore
        from bidagent.config import VECTOR_DIR
        exp_store = ExperienceStore(VECTOR_DIR)
        tips = exp_store.query_experience(f"{dim.name} {dim.description}", k=2)
        return [t for t in tips if t.strip()]
    except Exception:
        logger.debug("经验库查询失败(已忽略)", exc_info=True)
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

    # 同维度经验缓存：每个维度只查一次经验库，所有 chunk 共享
    dim_tips_cache: dict[str, list[str]] = {}

    for dim_id, chunk_ids in routing.items():
        dim = dims_by_id[dim_id]

        # 按维度缓存经验查询（只查一次，同维度 chunk 复用）
        if dim_id not in dim_tips_cache:
            dim_tips_cache[dim_id] = _query_experience_tips(dim)
        all_tips = dim_tips_cache[dim_id]

        # 从该维度的经验中过滤出全局未见过的
        fresh_tips = [t for t in all_tips if t not in seen_tips]
        if fresh_tips:
            seen_tips.update(fresh_tips)
            used_experiences.extend(fresh_tips)
        # 构建经验追加文本（对同维度的 chunk 一致）
        tips_suffix = ""
        if fresh_tips:
            tips_suffix = "\n\n【历史经验（仅供参考，勿盲从）】\n" + "\n".join(f"- {t}" for t in fresh_tips)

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
