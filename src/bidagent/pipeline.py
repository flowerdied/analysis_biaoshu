import logging
import os
from typing import Callable
from datetime import datetime, timezone
from pathlib import Path
from bidagent.models import Report, DimensionFinding, Feedback, CandidatePattern, EnterpriseCapability, AuditReport
from bidagent.llm.client import LLMClient
from bidagent.memory.feedback_store import extract_candidate_patterns
from bidagent.config import DB_PATH, OUTPUT_DIR
from bidagent.parsing.router import parse_file
from bidagent.parsing.chunker import split_chunks
from bidagent.schema.dimension_lib import load_dimensions
from bidagent.memory.relational_store import load_approved_dimensions
from bidagent.extraction.router import route_chunks_to_dimensions, chunk_map
from bidagent.extraction.extractor import extract_from_chunks
from bidagent.extraction.reducer import reduce_findings
from bidagent.audit.critic import audit_report
from bidagent import persistence

logger = logging.getLogger(__name__)

def analyze(
    paths: list[str],
    llm: LLMClient,
    *,
    enable_ocr: bool = False,
    db_path: str = DB_PATH,
    out_dir: str | None = None,
    progress_callback: Callable[[str, str, float], None] | None = None,
) -> Report:
    def _progress(stage: str, message: str, percent: float):
        if progress_callback:
            try:
                progress_callback(stage, message, percent)
            except Exception:
                logger.debug("进度回调异常(已忽略)", exc_info=True)

    _progress("parsing", "正在解析文档...", 5)

    # 1) 解析所有文件 → chunks(带页码/章节)。单个文件解析失败不影响其余。
    all_chunks = []
    names: list[str] = []
    for i, path in enumerate(paths):
        doc_id = f"doc{i}"
        try:
            chunks = parse_file(path, doc_id, enable_ocr=enable_ocr)
        except Exception as e:  # 隔离:一个坏文件不拖垮整批
            logger.error("解析失败,跳过 %s: %s", path, e, exc_info=True)
            continue
        logger.info("解析 %s → %d chunks", Path(path).name, len(chunks))
        all_chunks.extend(chunks)
        names.append(Path(path).name)
    all_chunks = split_chunks(all_chunks)
    logger.info("合计 %d chunks(切分后)", len(all_chunks))
    _progress("parsing", f"解析完成，共 {len(all_chunks)} 个文本块", 15)

    # 2) 维度库 = YAML 种子 + 人工审查通过项
    dimensions = load_dimensions(extra=load_approved_dimensions(db_path))
    _progress("extracting", f"加载 {len(dimensions)} 个维度规则", 20)

    # 3) Tier1 路由:维度 ↔ chunk
    routing = route_chunks_to_dimensions(all_chunks, dimensions)
    _progress("extracting", "正在提取维度内容...", 30)

    # 4) Tier2 提取(map)→ 归并去重 + 冲突(reduce)
    # 统计总调用次数，用于在 30%~60% 区间内上报进度
    total_extractions = sum(len(chunk_ids) for chunk_ids in routing.values())
    def _extraction_progress(current: int, total: int, label: str):
        pct = 30 + (current / total) * 30 if total > 0 else 60
        _progress("extracting", f"提取维度 ({current}/{total}): {label}", pct)

    findings, used_experiences = extract_from_chunks(
        routing, chunk_map(all_chunks), dimensions, llm,
        progress_callback=_extraction_progress,
    )
    _progress("extracting", f"提取完成，共 {len(findings)} 条发现", 60)
    merged, conflicts = reduce_findings(findings)
    logger.info("提取 %d 条 finding → 归并 %d 维度, %d 冲突", len(findings), len(merged), len(conflicts))
    if used_experiences:
        logger.info("本次参考了 %d 条审核标准", len(used_experiences))
    _progress("reducing", "合并结果与冲突检测完成", 75)

    # 5) 未命中任何 chunk 的维度 → 视为缺失
    missing = [d.id for d in dimensions if not routing.get(d.id)]
    report = Report(
        doc_id=",".join(names) if names else ",".join(f"doc{i}" for i in range(len(paths))),
        dimensions=merged, missing_dimensions=missing, conflicts=conflicts,
        experiences_used=used_experiences,
    )
    # 6) Critic 审计(传 routing 把复查语料限定到相关 chunk,省 token)
    _progress("auditing", "正在审计证据可靠性...", 85)
    report = audit_report(report, all_chunks, dimensions, llm, routing=routing)
    _progress("auditing", "审计完成", 88)

    # 7) 隐藏应标要求推理
    _progress("inferring", "正在推断隐藏应标要求...", 88)
    try:
        from bidagent.regulations.regulation_lib import load_regulations
        from bidagent.memory.vector_store import ExperienceStore
        from bidagent.inference.hidden_infer import infer_hidden_requirements
        from bidagent.config import VECTOR_DIR

        regulations = load_regulations()  # 仅 YAML 种子
        exp_store = ExperienceStore(VECTOR_DIR)
        report.hidden_dimensions = infer_hidden_requirements(
            report, regulations, llm=llm, experience_store=exp_store,
        )
        _progress("inferring",
                  f"隐藏应标要求推理完成(~{len(report.hidden_dimensions)} 条)", 95)
    except Exception:
        logger.warning("隐藏应标要求推理失败(已忽略)", exc_info=True)
        report.hidden_dimensions = []

    # 8) 经验合成：LLM 从本次分析中总结可复用经验 → 写入自动经验库（待人工提炼）
    _progress("experience", "正在总结分析经验...", 95)
    try:
        from bidagent.memory.experience_synthesizer import synthesize_from_report
        from bidagent.memory.auto_experience_store import AutoExperienceStore
        from bidagent.config import VECTOR_DIR

        experiences = synthesize_from_report(report, llm)
        if experiences:
            store = AutoExperienceStore(VECTOR_DIR)
            doc_names = names if names else [os.path.basename(p) for p in paths]
            for exp in experiences:
                store.add(exp, {
                    "source": "post-analysis",
                    "doc_names": doc_names,
                    "task_id": report.doc_id,
                })
            logger.info("分析经验已写入自动经验库: %d 条", len(experiences))
    except Exception:
        logger.warning("分析经验合成失败(已忽略)", exc_info=True)

    _progress("experience", "经验总结完成", 96)

    # 9)(可选)持久化中间产物供人工核验:切分后的 chunks + 最终 report
    if out_dir:
        run_dir = persistence.make_run_dir(out_dir, names or [Path(p).name for p in paths])
        artifacts = persistence.dump_artifacts(all_chunks, report, run_dir)
        logger.info("中间产物已落盘 → %s", run_dir)
        report.summary = str(run_dir)  # 记下落盘位置,方便回查

    _progress("complete", "分析完成", 100)

    # 保存分析历史 — 关联本次产出的经验和提取参考的经验
    try:
        from bidagent.memory.analysis_history import AnalysisHistoryStore
        from bidagent.memory.vector_store import ExperienceStore
        from bidagent.models import AnalysisRecord
        from bidagent.config import VECTOR_DIR

        hist = AnalysisHistoryStore(db_path or DB_PATH)
        exp_store = ExperienceStore(VECTOR_DIR)

        # 找到本次分析中参考的经验在经验库中对应的 ID
        linked_exp_ids: list[str] = []
        if used_experiences:
            all_entries = exp_store.list_all()  # 从 SQLite 获取所有结构化经验条目
            for used_text in used_experiences:
                for entry in all_entries:
                    # 用前 60 字符匹配（经验文本可能被截断）
                    if (entry.standard[:60] in used_text or used_text[:60] in entry.standard):
                        if entry.id not in linked_exp_ids:
                            linked_exp_ids.append(entry.id)

        # 统计隐藏要求中来自经验的条数
        exp_hidden = [h for h in report.hidden_dimensions if "经验" in h.category or "exp" in h.dimension_id.lower()]
        # 统计隐藏要求中来自法规的条数
        reg_hidden = [h for h in report.hidden_dimensions if h not in exp_hidden]

        summary_parts = [
            f"命中 {sum(1 for d in report.dimensions if d.found)}/{len(report.dimensions)}",
            f"隐藏要求 {len(report.hidden_dimensions)}（法规 {len(reg_hidden)} + 经验 {len(exp_hidden)}）",
        ]
        if used_experiences:
            summary_parts.append(f"参考审核标准 {len(used_experiences)} 条")
        if linked_exp_ids:
            summary_parts.append(f"关联经验 {linked_exp_ids}")

        hist.save(AnalysisRecord(
            task_id=report.doc_id or f"run_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            doc_names=[os.path.basename(p) for p in paths],
            dimension_hits=sum(1 for d in report.dimensions if d.found),
            dimension_total=len(report.dimensions),
            hidden_count=len(report.hidden_dimensions),
            output_dir=out_dir or "",
            linked_experience_ids=linked_exp_ids,
            report_summary="; ".join(summary_parts),
        ))
    except Exception:
        logger.warning("分析历史保存失败(已忽略)", exc_info=True)

    return report


def apply_feedback(feedback: Feedback, llm: LLMClient) -> list[CandidatePattern]:
    """流程2:记录反馈 → LLM 提炼候选规律。返回候选规律交人工审查,本函数不直接写库。

    人工审查 gate(由人决定):
      通过   → save_approved_dimension(DimensionSpec(...), db, approved_by)
      不通过 → ExperienceStore.add_experience(reason, {...})
    """
    return extract_candidate_patterns(feedback, llm)


# ---- Step 3: 自资质审验 ----

def run_self_audit(
    tender_path: str,
    enterprise_paths: list[str],
    llm: LLMClient,
    *,
    enable_ocr: bool = False,
    db_path: str = DB_PATH,
    generate_qa: bool = True,
) -> AuditReport:
    """自资质审验:标书 vs 企业能力 → 匹配打分 + 可选答疑。

    1) 解析标书 → 提取现有的报告
    2) 解析企业文件 → 提取 EnterpriseCapability
    3) 匹配 + 打分
    4) (可选)LLM 答疑生成
    """
    # 复用 run_self_audit_from_report,先分析标书得到 Report
    tender_report = analyze([tender_path], llm, enable_ocr=enable_ocr, db_path=db_path)
    return run_self_audit_from_report(tender_report, enterprise_paths, llm, generate_qa=generate_qa)


def run_self_audit_from_report(
    report: Report,
    enterprise_paths: list[str],
    llm: LLMClient,
    *,
    generate_qa: bool = True,
) -> AuditReport:
    """自资质审验:复用已有标书分析报告,只解析企业文件 → 匹配打分。"""
    from bidagent.enterprise.enterprise_parser import parse_enterprise_file
    from bidagent.audit.scorer import score_audit
    from bidagent.audit.qa_generator import generate_qa_advice

    capabilities: list[EnterpriseCapability] = []
    for ent_path in enterprise_paths:
        caps = parse_enterprise_file(ent_path)
        capabilities.extend(caps)
        logger.info("企业文件 %s → %d 条能力", ent_path, len(caps))

    audit = score_audit(report, capabilities)
    if generate_qa:
        generate_qa_advice(audit, llm)
    return audit
