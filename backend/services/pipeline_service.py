"""Pipeline 异步服务 — 将同步 pipeline 包装为可后台运行的异步任务。"""
import asyncio
import logging
from pathlib import Path
from bidagent import pipeline
from bidagent.models import Feedback, CandidatePattern, DimensionSpec
from bidagent.memory.relational_store import save_approved_dimension
from bidagent.memory.vector_store import ExperienceStore
from bidagent.schema.dimension_lib import load_dimensions
from bidagent.config import VECTOR_DIR
from backend.services.sse_manager import SSEManager
from backend.services.task_store import TaskStore
from backend.schemas import FeedbackRequest, CandidatePatternResponse

logger = logging.getLogger(__name__)


class PipelineService:
    def __init__(self, llm, db_path: str, sse_manager: SSEManager, task_store: TaskStore):
        self.llm = llm
        self.db_path = db_path
        self.sse = sse_manager
        self.task_store = task_store

    async def run_analysis(self, task_id: str, file_paths: list[str], out_dir: str | None):
        """在 executor 中运行同步 analyze，通过 SSE 推送进度。"""
        self.task_store.update_status(task_id, "running")

        def progress_callback(stage: str, message: str, percent: float):
            self.sse.push(task_id, "progress", {
                "stage": stage, "message": message, "percent": percent
            })

        def _run():
            return pipeline.analyze(
                file_paths, self.llm,
                db_path=self.db_path,
                out_dir=out_dir,
                progress_callback=progress_callback,
            )

        loop = asyncio.get_event_loop()
        try:
            report = await loop.run_in_executor(None, _run)
        except Exception as e:
            logger.exception("分析任务 %s 失败", task_id)
            self.sse.push(task_id, "error", {"message": str(e)})
            self.task_store.set_error(task_id, str(e))
            raise

        hit = sum(1 for d in report.dimensions if d.found)
        total = len(report.dimensions) + len(report.missing_dimensions)
        max_page = 0
        for d in report.dimensions:
            for e in d.evidence:
                if e.page > max_page:
                    max_page = e.page

        report_dict = report.model_dump()
        self.task_store.set_report(task_id, report_dict, hit=hit, total=total, page_count=max_page)
        self.sse.push(task_id, "complete", {"task_id": task_id})
        return report

    def apply_feedback(self, task_id: str, feedback: FeedbackRequest) -> tuple[list[CandidatePatternResponse], str]:
        """处理用户反馈，返回 (LLM 提炼的候选模式列表, 提取状态)。

        提取状态:
          - "ok": LLM 成功提炼出候选模式
          - "llm_unavailable": LLM 未配置或不可用
          - "no_patterns": LLM 可用但未提炼出新模式
        """
        if self.llm is None:
            logger.warning("LLM 未配置，无法提炼候选模式。task_id=%s", task_id)
            return [], "llm_unavailable"

        fb = Feedback(
            doc_id=task_id,
            missed_dimensions=[m.name for m in feedback.missed],
            wrong_dimensions=[w.dim_id for w in feedback.wrong],
            raw="\n".join(
                [f"错误: {w.dim_id} - {w.reason}" for w in feedback.wrong] +
                [f"遗漏: {m.name} ({m.category})" for m in feedback.missed]
            )
        )
        patterns = pipeline.apply_feedback(fb, self.llm)
        result = [
            CandidatePatternResponse(
                index=i,
                dimension_name=p.dimension_name,
                find_hints=p.find_hints,
                locate_in=p.locate_in,
                reason=p.reason,
            )
            for i, p in enumerate(patterns)
        ]
        status = "ok" if result else "no_patterns"

        # 经验合成：LLM 从反馈中总结可复用经验 → 写入自动经验库（待人工提炼）
        try:
            from bidagent.memory.experience_synthesizer import synthesize_from_feedback
            from bidagent.memory.auto_experience_store import AutoExperienceStore
            from bidagent.config import VECTOR_DIR

            experiences = synthesize_from_feedback(fb, patterns, self.llm)
            if experiences:
                store = AutoExperienceStore(VECTOR_DIR)
                for exp in experiences:
                    store.add(exp, {
                        "source": "post-feedback",
                        "task_id": task_id,
                    })
                logger.info("反馈经验已写入自动经验库: %d 条", len(experiences))
        except Exception:
            logger.warning("反馈经验合成失败(已忽略)", exc_info=True)

        return result, status

    def approve_pattern(self, pattern: CandidatePatternResponse, approved: bool):
        """批准 → SQLite，拒绝 → ChromaDB。"""
        if approved:
            import re
            dims = load_dimensions()
            from bidagent.memory.relational_store import load_approved_dimensions
            nums = []
            for d in dims + load_approved_dimensions(self.db_path):
                m = re.fullmatch(r"D(\d+)", d.id)
                if m:
                    nums.append(int(m.group(1)))
            next_id = f"D{max(nums) + 1}" if nums else "D1"
            spec = DimensionSpec(
                id=next_id, name=pattern.dimension_name, category="反馈",
                requirement_type="信息性", find_hints=pattern.find_hints,
                locate_in=pattern.locate_in, description=pattern.reason,
            )
            save_approved_dimension(spec, self.db_path, approved_by="web-feedback")
        else:
            # 拒绝的候选模式写入自动经验库（非 ChromaDB），供后续提炼参考
            from bidagent.memory.auto_experience_store import AutoExperienceStore
            auto_store = AutoExperienceStore(VECTOR_DIR)
            auto_store.add(
                f"[未通过反馈] {pattern.dimension_name}: {pattern.reason}",
                {"source": "post-feedback-rejected", "dimension_name": pattern.dimension_name},
            )

    async def run_self_audit_async(self, task_id: str, tender_report_json: dict,
                                    enterprise_paths: list[str]):
        """异步执行自资质审验,复用已有标书报告,通过 SSE 推送进度。"""
        self.task_store.update_self_audit_status(task_id, "running")

        def _run():
            from bidagent.models import Report
            from bidagent.pipeline import run_self_audit_from_report
            report = Report(**tender_report_json)
            return run_self_audit_from_report(
                report, enterprise_paths, self.llm, generate_qa=True,
            )

        loop = asyncio.get_event_loop()
        try:
            self.sse.push(task_id + "_self_audit", "progress", {
                "stage": "enterprise_parsing",
                "message": "正在解析企业文件...",
                "percent": 10,
            })
            audit = await loop.run_in_executor(None, _run)
            self.sse.push(task_id + "_self_audit", "progress", {
                "stage": "audit_complete",
                "message": f"自审完成:满足 {audit.satisfied_count}/{audit.fatal_count} 废标风险",
                "percent": 95,
            })

            report_dict = audit.model_dump()
            self.task_store.set_self_audit_report(
                task_id, report_dict,
                capability_count=len(audit.capabilities),
                fatal_count=audit.fatal_count,
                satisfied_count=audit.satisfied_count,
                total_score=audit.total_score,
                max_score=audit.max_score,
            )
            self.sse.push(task_id + "_self_audit", "complete", {"task_id": task_id})
            return audit
        except Exception as e:
            logger.exception("自审任务 %s 失败", task_id)
            self.sse.push(task_id + "_self_audit", "error", {"message": f"自审失败: {e}"})
            self.task_store.set_self_audit_error(task_id, str(e))
            raise
