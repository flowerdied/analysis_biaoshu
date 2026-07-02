"""自动经验存储：LLM 自动总结的原始经验，仅供提炼原材料，不直接参与推理。

与 ExperienceStore 的区别：
  - 本库：无人审核的自动经验（原材料）
  - ExperienceStore：人工审核后的结构化标准（可信，可参与 LLM 推理）
"""

import json
import os
import sqlite3
from datetime import datetime, timezone


class AutoExperienceStore:
    """LLM 自动总结的经验 — SQLite 存储（无 ChromaDB 同步）。"""

    def __init__(self, persist_dir: str):
        os.makedirs(persist_dir, exist_ok=True)
        self._db_path = os.path.join(persist_dir, "auto_experiences.db")
        self._init()

    def _init(self):
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS auto_experiences (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    source TEXT DEFAULT '',
                    doc_names TEXT DEFAULT '',
                    task_id TEXT DEFAULT '',
                    created_at TEXT DEFAULT ''
                )
            """)

    def add(self, text: str, meta: dict | None = None) -> int:
        """添加一条自动经验，返回自增 ID。"""
        meta = meta or {}
        now = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self._db_path) as conn:
            cur = conn.execute(
                "INSERT INTO auto_experiences(text, source, doc_names, task_id, created_at) VALUES(?,?,?,?,?)",
                (text,
                 meta.get("source", ""),
                 json.dumps(meta.get("doc_names", []), ensure_ascii=False),
                 meta.get("task_id", ""),
                 now)
            )
            return cur.lastrowid

    def list_all(self, limit: int = 100) -> list[dict]:
        """获取所有自动经验（最新在前）。"""
        with sqlite3.connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT id, text, source, doc_names, task_id, created_at FROM auto_experiences ORDER BY id DESC LIMIT ?",
                (limit,)
            ).fetchall()
        return [_row_to_dict(r) for r in rows]

    def list_by_task(self, task_id: str) -> list[dict]:
        """获取某次分析任务的所有自动经验。"""
        with sqlite3.connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT id, text, source, doc_names, task_id, created_at FROM auto_experiences WHERE task_id = ? ORDER BY id",
                (task_id,)
            ).fetchall()
        return [_row_to_dict(r) for r in rows]

    def list_by_source(self, source: str, limit: int = 100) -> list[dict]:
        """按来源筛选（post-analysis / post-feedback）。"""
        with sqlite3.connect(self._db_path) as conn:
            rows = conn.execute(
                "SELECT id, text, source, doc_names, task_id, created_at FROM auto_experiences WHERE source = ? ORDER BY id DESC LIMIT ?",
                (source, limit)
            ).fetchall()
        return [_row_to_dict(r) for r in rows]

    def count(self) -> int:
        with sqlite3.connect(self._db_path) as conn:
            return conn.execute("SELECT COUNT(*) FROM auto_experiences").fetchone()[0]


def _row_to_dict(row) -> dict:
    return {
        "id": row[0],
        "text": row[1],
        "source": row[2],
        "doc_names": json.loads(row[3]) if row[3] else [],
        "task_id": row[4],
        "created_at": row[5],
    }
