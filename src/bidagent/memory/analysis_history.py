"""分析历史 SQLite 存储。"""
import json, sqlite3, os
from datetime import datetime, timezone
from bidagent.models import AnalysisRecord


class AnalysisHistoryStore:
    def __init__(self, db_path: str):
        self._db = db_path
        self._init()

    def _init(self):
        with sqlite3.connect(self._db) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS analysis_history (
                    task_id TEXT PRIMARY KEY,
                    doc_names TEXT DEFAULT '[]',
                    created_at TEXT DEFAULT '',
                    status TEXT DEFAULT 'completed',
                    dimension_hits INTEGER DEFAULT 0,
                    dimension_total INTEGER DEFAULT 0,
                    hidden_count INTEGER DEFAULT 0,
                    output_dir TEXT DEFAULT '',
                    linked_experience_ids TEXT DEFAULT '[]',
                    linked_standard_ids TEXT DEFAULT '[]',
                    report_summary TEXT DEFAULT ''
                )
            """)

    def save(self, record: AnalysisRecord):
        record.created_at = record.created_at or datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self._db) as conn:
            conn.execute("""INSERT OR REPLACE INTO analysis_history VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (record.task_id, json.dumps(record.doc_names, ensure_ascii=False),
                 record.created_at, record.status,
                 record.dimension_hits, record.dimension_total,
                 record.hidden_count, record.output_dir,
                 json.dumps(record.linked_experience_ids, ensure_ascii=False),
                 json.dumps(record.linked_standard_ids, ensure_ascii=False),
                 record.report_summary))

    def get(self, task_id: str) -> AnalysisRecord | None:
        with sqlite3.connect(self._db) as conn:
            row = conn.execute("SELECT * FROM analysis_history WHERE task_id = ?", (task_id,)).fetchone()
        if not row: return None
        return AnalysisRecord(task_id=row[0], doc_names=json.loads(row[1]), created_at=row[2],
            status=row[3], dimension_hits=row[4], dimension_total=row[5],
            hidden_count=row[6], output_dir=row[7],
            linked_experience_ids=json.loads(row[8]), linked_standard_ids=json.loads(row[9]),
            report_summary=row[10])

    def list_all(self, limit: int = 50) -> list[AnalysisRecord]:
        with sqlite3.connect(self._db) as conn:
            rows = conn.execute("SELECT * FROM analysis_history ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [AnalysisRecord(task_id=r[0], doc_names=json.loads(r[1]), created_at=r[2],
            status=r[3], dimension_hits=r[4], dimension_total=r[5],
            hidden_count=r[6], output_dir=r[7],
            linked_experience_ids=json.loads(r[8]), linked_standard_ids=json.loads(r[9]),
            report_summary=r[10]) for r in rows]

    def link_experience(self, task_id: str, experience_id: str):
        rec = self.get(task_id)
        if rec and experience_id not in rec.linked_experience_ids:
            rec.linked_experience_ids.append(experience_id)
            self.save(rec)

    def link_standard(self, task_id: str, standard_id: str):
        rec = self.get(task_id)
        if rec and standard_id not in rec.linked_standard_ids:
            rec.linked_standard_ids.append(standard_id)
            self.save(rec)
