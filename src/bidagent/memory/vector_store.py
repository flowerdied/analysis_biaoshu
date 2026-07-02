"""经验知识库:SQLite 做主存储(CRUD),Chroma 做语义搜索(自动同步)。"""
import json, logging, sqlite3, os
from datetime import datetime, timezone
from bidagent.models import ExperienceStandard

logger = logging.getLogger(__name__)


class ExperienceStore:
    """经验知识库 —— 两级存储:SQLite(结构化 CRUD)+ Chroma(语义检索)。"""

    def __init__(self, persist_dir: str, collection: str = "experience_kb") -> None:
        os.makedirs(persist_dir, exist_ok=True)
        self._db_path = os.path.join(persist_dir, "experience.db")
        self._persist_dir = persist_dir
        self._init_sqlite()
        self._init_chroma(collection)

    # ---- SQLite ----
    def _init_sqlite(self):
        os.makedirs(os.path.dirname(self._db_path) or ".", exist_ok=True)
        with sqlite3.connect(self._db_path) as conn:
            # 检查表是否存在旧 schema(scenario+action),如果有则重建
            try:
                cur = conn.execute("PRAGMA table_info(experience_standards)")
                cols = {row[1] for row in cur.fetchall()}
                if cols and "standard" not in cols:
                    conn.execute("DROP TABLE IF EXISTS experience_standards")
            except sqlite3.OperationalError:
                pass  # 表不存在,正常
            conn.execute("""
                CREATE TABLE IF NOT EXISTS experience_standards (
                    id TEXT PRIMARY KEY,
                    standard TEXT NOT NULL DEFAULT '',
                    source TEXT DEFAULT '',
                    category TEXT DEFAULT '',
                    tags TEXT DEFAULT '[]',
                    created_at TEXT DEFAULT '',
                    updated_at TEXT DEFAULT ''
                )
            """)

    def _row_to_model(self, row) -> ExperienceStandard:
        return ExperienceStandard(
            id=row[0], standard=row[1], source=row[2],
            category=row[3], tags=json.loads(row[4] or "[]"),
            created_at=row[5], updated_at=row[6],
        )

    def _get_chroma_ids(self) -> set[str]:
        """获取 ChromaDB 中已同步的条目 ID 集合（即用户手动保存过的）。"""
        if self._col is None or self._col.count() == 0:
            return set()
        try:
            res = self._col.get()
            return set(res.get("ids") or [])
        except Exception:
            return set()

    def list_all(self, category: str | None = None, search: str = "",
                 *, chroma_only: bool = True) -> list[ExperienceStandard]:
        """列出经验条目。chroma_only=True 时只返回已同步到 ChromaDB 的（用户保存过的）。"""
        with sqlite3.connect(self._db_path) as conn:
            sql = "SELECT * FROM experience_standards"
            params = ()
            if category:
                sql += " WHERE category = ?"; params = (category,)
            if search:
                sql += (" WHERE" if "WHERE" not in sql else " AND") + " (standard LIKE ?)"
                params += (f"%{search}%",)
            sql += " ORDER BY id"
            rows = conn.execute(sql, params).fetchall()
        results = [self._row_to_model(r) for r in rows]
        if chroma_only:
            saved_ids = self._get_chroma_ids()
            results = [r for r in results if r.id in saved_ids]
        return results

    def get_by_id(self, exp_id: str) -> ExperienceStandard | None:
        with sqlite3.connect(self._db_path) as conn:
            row = conn.execute("SELECT * FROM experience_standards WHERE id = ?", (exp_id,)).fetchone()
        return self._row_to_model(row) if row else None

    def add(self, entry: ExperienceStandard, *, sync_chroma: bool = True) -> ExperienceStandard:
        """创建经验条目。sync_chroma=False 时只写 SQLite，不同步 ChromaDB。"""
        if not entry.id:
            with sqlite3.connect(self._db_path) as conn:
                max_id = conn.execute("SELECT MAX(CAST(SUBSTR(id,2) AS INTEGER)) FROM experience_standards").fetchone()[0]
                entry.id = f"E{(max_id or 0) + 1}"
        now = datetime.now(timezone.utc).isoformat()
        entry.created_at = entry.created_at or now
        entry.updated_at = now
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO experience_standards(id, standard, source, category, tags, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
                (entry.id, entry.standard, entry.source, entry.category,
                 json.dumps(entry.tags, ensure_ascii=False), entry.created_at, entry.updated_at))
        if sync_chroma:
            self._sync_chroma(entry.id, entry.standard, {"category": entry.category, "id": entry.id})
        return entry

    def update(self, entry: ExperienceStandard) -> ExperienceStandard | None:
        """更新经验条目(SQL + Chroma)。"""
        existing = self.get_by_id(entry.id)
        if not existing:
            return None
        entry.updated_at = datetime.now(timezone.utc).isoformat()
        entry.created_at = existing.created_at
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "UPDATE experience_standards SET standard=?, source=?, category=?, tags=?, updated_at=? WHERE id=?",
                (entry.standard, entry.source, entry.category,
                 json.dumps(entry.tags, ensure_ascii=False), entry.updated_at, entry.id))
        self._sync_chroma(entry.id, entry.standard, {"category": entry.category, "id": entry.id})
        logger.info("经验条目 %s 已更新", entry.id)
        return entry

    def delete(self, exp_id: str) -> bool:
        """删除经验条目(SQL + Chroma)。"""
        with sqlite3.connect(self._db_path) as conn:
            cur = conn.execute("DELETE FROM experience_standards WHERE id = ?", (exp_id,))
            if cur.rowcount == 0:
                return False
        self._delete_chroma(exp_id)
        logger.info("经验条目 %s 已删除", exp_id)
        return True

    # ---- Chroma (语义搜索) ----
    def _init_chroma(self, collection: str):
        try:
            import chromadb
            self._chroma = chromadb.PersistentClient(path=self._persist_dir)
            self._col = self._chroma.get_or_create_collection(collection)
        except Exception:
            logger.warning("Chroma 初始化失败,语义搜索将不可用", exc_info=True)
            self._chroma = None
            self._col = None

    def _sync_chroma(self, exp_id: str, text: str, meta: dict):
        if self._col is None:
            return
        try:
            self._delete_chroma(exp_id)  # 先删旧向量再插入新向量
            self._col.add(ids=[exp_id], documents=[text], metadatas=[meta])
        except Exception:
            logger.warning("Chroma 同步失败(已忽略)", exc_info=True)

    def _delete_chroma(self, exp_id: str):
        if self._col is None:
            return
        try:
            self._col.delete(ids=[exp_id])
        except Exception:
            pass

    def search(self, query: str, k: int = 5) -> list[dict]:
        """语义搜索(Chroma),返回 {id, standard, meta}。"""
        if self._col is None or self._col.count() == 0:
            return []
        try:
            results = self._col.query(query_texts=[query], n_results=min(k, self._col.count()))
            ids = (results.get("ids") or [[]])[0]
            docs = (results.get("documents") or [[]])[0]
            metas = (results.get("metadatas") or [[]])[0]
            return [{"id": i, "standard": d, "meta": m} for i, d, m in zip(ids, docs, metas)]
        except Exception:
            logger.warning("Chroma 搜索失败", exc_info=True)
            return []

    # 向后兼容旧接口
    def add_experience(self, text: str, meta: dict | None = None) -> None:
        """旧接口:添加自由文本经验(转为 ExperienceStandard)。"""
        entry = ExperienceStandard(
            standard=text,
            source=meta.get("source", "") if meta else "",
            tags=list(meta.values()) if meta else [],
        )
        self.add(entry)

    def query_experience(self, query: str, k: int = 3) -> list[str]:
        """旧接口:语义搜索返回文本列表(向后兼容)。"""
        results = self.search(query, k)
        return [r["standard"] for r in results]

    def get_all_experiences(self) -> list[str]:
        """返回向量库中所有经验文本（用于 LLM 全局判断重要度）。"""
        if self._col is None or self._col.count() == 0:
            return []
        try:
            res = self._col.get()
            return res.get("documents") or []
        except Exception:
            return []

    def count(self) -> int:
        if self._col is None:
            return 0
        return self._col.count()
