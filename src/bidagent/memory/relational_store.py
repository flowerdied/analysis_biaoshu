import json
import sqlite3
from datetime import datetime, timezone

from bidagent.models import DimensionSpec


def _connect(db: str) -> sqlite3.Connection:
    return sqlite3.connect(db, timeout=5.0)


def init_db(db: str) -> None:
    with _connect(db) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS approved_dimensions (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                approved_by TEXT,
                approved_at TEXT
            )
            """
        )


def save_approved_dimension(spec: DimensionSpec, db: str, approved_by: str = "") -> None:
    init_db(db)
    approved_at = datetime.now(timezone.utc).isoformat()
    with _connect(db) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO approved_dimensions(id, payload, approved_by, approved_at) VALUES (?,?,?,?)",
            (spec.id, spec.model_dump_json(), approved_by, approved_at),
        )


def load_approved_dimensions(db: str) -> list[DimensionSpec]:
    init_db(db)
    with _connect(db) as conn:
        rows = conn.execute("SELECT payload FROM approved_dimensions").fetchall()
    return [DimensionSpec.model_validate_json(r[0]) for r in rows]
