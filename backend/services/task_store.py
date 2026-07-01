"""任务元数据持久化 — JSON 文件存储。"""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from backend.schemas import TaskInfo, TaskListResponse, SelfAuditTaskInfo


class TaskStore:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._index_path = self.data_dir / "_tasks_index.json"
        self._tasks: dict[str, TaskInfo] = {}
        self._self_audit_index_path = self.data_dir / "_self_audit_tasks_index.json"
        self._self_audit_tasks: dict[str, SelfAuditTaskInfo] = {}
        self._load_index()
        self._load_self_audit_index()

    def _load_index(self):
        if self._index_path.exists():
            raw = json.loads(self._index_path.read_text(encoding="utf-8"))
            self._tasks = {k: TaskInfo(**v) for k, v in raw.items()}

    def _save_index(self):
        raw = {k: v.model_dump() for k, v in self._tasks.items()}
        self._index_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")

    def _load_self_audit_index(self):
        if self._self_audit_index_path.exists():
            raw = json.loads(self._self_audit_index_path.read_text(encoding="utf-8"))
            self._self_audit_tasks = {k: SelfAuditTaskInfo(**v) for k, v in raw.items()}

    def _save_self_audit_index(self):
        raw = {k: v.model_dump() for k, v in self._self_audit_tasks.items()}
        self._self_audit_index_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")

    def create_task(self, doc_names: list[str], source_dir: str = "") -> TaskInfo:
        task_id = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).isoformat()
        t = TaskInfo(task_id=task_id, doc_names=doc_names, created_at=now, status="queued", source_dir=source_dir)
        self._tasks[task_id] = t
        self._save_index()
        return t

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        return self._tasks.get(task_id)

    def update_status(self, task_id: str, status: str):
        if task_id in self._tasks:
            self._tasks[task_id].status = status
            self._save_index()

    def set_report(self, task_id: str, report: dict, hit: int, total: int, page_count: int):
        if task_id in self._tasks:
            t = self._tasks[task_id]
            t.status = "completed"
            t.report = report
            t.dimension_hit = hit
            t.dimension_total = total
            t.page_count = page_count
            self._save_index()

    def set_error(self, task_id: str, error: str):
        if task_id in self._tasks:
            t = self._tasks[task_id]
            t.status = "failed"
            t.error = error
            self._save_index()

    def set_render_pdf(self, task_id: str, render_pdf: str):
        if task_id in self._tasks:
            self._tasks[task_id].render_pdf = render_pdf
            self._save_index()

    def list_tasks(self, page: int = 1, limit: int = 20, q: str = "") -> TaskListResponse:
        tasks = list(self._tasks.values())
        tasks.sort(key=lambda t: t.created_at, reverse=True)
        if q:
            q_lower = q.lower()
            tasks = [t for t in tasks if any(q_lower in name.lower() for name in t.doc_names)]
        total = len(tasks)
        start = (page - 1) * limit
        end = start + limit
        return TaskListResponse(tasks=tasks[start:end], total=total, page=page, limit=limit)

    def delete_task(self, task_id: str) -> bool:
        if task_id in self._tasks:
            del self._tasks[task_id]
            self._save_index()
            return True
        return False

    # ── 自资质审验任务 (嵌套在分析任务下) ──────────────────

    def _self_audit_key(self, analysis_task_id: str) -> str:
        return f"{analysis_task_id}_self_audit"

    def create_self_audit_task(self, analysis_task_id: str, enterprise_names: list[str]) -> SelfAuditTaskInfo:
        now = datetime.now(timezone.utc).isoformat()
        t = SelfAuditTaskInfo(
            task_id=analysis_task_id, status="queued",
            enterprise_names=enterprise_names, created_at=now,
        )
        key = self._self_audit_key(analysis_task_id)
        self._self_audit_tasks[key] = t
        self._save_self_audit_index()
        return t

    def get_self_audit_task(self, analysis_task_id: str) -> Optional[SelfAuditTaskInfo]:
        key = self._self_audit_key(analysis_task_id)
        return self._self_audit_tasks.get(key)

    def update_self_audit_status(self, analysis_task_id: str, status: str):
        key = self._self_audit_key(analysis_task_id)
        if key in self._self_audit_tasks:
            self._self_audit_tasks[key].status = status
            self._save_self_audit_index()

    def set_self_audit_report(self, analysis_task_id: str, report: dict, capability_count: int,
                               fatal_count: int, satisfied_count: int,
                               total_score: float, max_score: float):
        key = self._self_audit_key(analysis_task_id)
        if key in self._self_audit_tasks:
            t = self._self_audit_tasks[key]
            t.status = "completed"
            t.audit_report = report
            t.capability_count = capability_count
            t.fatal_count = fatal_count
            t.satisfied_count = satisfied_count
            t.total_score = total_score
            t.max_score = max_score
            self._save_self_audit_index()

    def set_self_audit_error(self, analysis_task_id: str, error: str):
        key = self._self_audit_key(analysis_task_id)
        if key in self._self_audit_tasks:
            t = self._self_audit_tasks[key]
            t.status = "failed"
            t.error = error
            self._save_self_audit_index()
