"""经验知识库 CRUD API。"""
import os
from fastapi import APIRouter, HTTPException, Request
from backend.schemas import ExperienceItem, ExperienceCreate, ExperienceUpdate
from bidagent.memory.vector_store import ExperienceStore
from bidagent.config import VECTOR_DIR
from bidagent.models import ExperienceStandard

router = APIRouter(prefix="/api/experience", tags=["experience"])


def _store(request: Request) -> ExperienceStore:
    persist_dir = VECTOR_DIR or ".bidagent_vectors"
    os.makedirs(persist_dir, exist_ok=True)
    return ExperienceStore(persist_dir)

@router.get("", response_model=list[ExperienceItem])
async def list_experience(request: Request, category: str | None = None, search: str = ""):
    return [
        ExperienceItem(**e.model_dump())
        for e in _store(request).list_all(category=category, search=search)
    ]

@router.get("/{exp_id}", response_model=ExperienceItem)
async def get_experience(exp_id: str, request: Request):
    entry = _store(request).get_by_id(exp_id)
    if not entry:
        raise HTTPException(404, "不存在")
    return ExperienceItem(**entry.model_dump())

@router.post("", response_model=ExperienceItem)
async def create_experience(body: ExperienceCreate, request: Request):
    entry = ExperienceStandard(
        standard=body.standard,
        source=body.source or "",
        category=body.category or "",
        tags=body.tags or [],
    )
    result = _store(request).add(entry)
    return ExperienceItem(**result.model_dump())

@router.put("/{exp_id}", response_model=ExperienceItem)
async def update_experience(exp_id: str, body: ExperienceUpdate, request: Request):
    entry = _store(request).get_by_id(exp_id)
    if not entry:
        raise HTTPException(404, "不存在")
    if body.standard is not None: entry.standard = body.standard
    if body.source is not None: entry.source = body.source
    if body.category is not None: entry.category = body.category
    if body.tags is not None: entry.tags = body.tags
    result = _store(request).update(entry)
    return ExperienceItem(**result.model_dump()) if result else None

@router.delete("/{exp_id}")
async def delete_experience(exp_id: str, request: Request):
    if not _store(request).delete(exp_id):
        raise HTTPException(404, "不存在")
    return {"ok": True}
