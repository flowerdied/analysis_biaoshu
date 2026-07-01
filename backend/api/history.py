"""分析历史 API。"""
from fastapi import APIRouter, Request
from bidagent.memory.analysis_history import AnalysisHistoryStore
from bidagent.config import DB_PATH

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
async def list_history(request: Request, limit: int = 50):
    store = AnalysisHistoryStore(DB_PATH)
    return [r.model_dump() for r in store.list_all(limit)]


@router.get("/{task_id}")
async def get_history(task_id: str, request: Request):
    store = AnalysisHistoryStore(DB_PATH)
    rec = store.get(task_id)
    if not rec:
        return {}
    return rec.model_dump()


@router.post("/{task_id}/link-experience")
async def link_experience(task_id: str, body: dict, request: Request):
    store = AnalysisHistoryStore(DB_PATH)
    store.link_experience(task_id, body["experience_id"])
    return {"ok": True}


@router.post("/{task_id}/link-standard")
async def link_standard(task_id: str, body: dict, request: Request):
    store = AnalysisHistoryStore(DB_PATH)
    store.link_standard(task_id, body["standard_id"])
    return {"ok": True}
