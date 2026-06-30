"""维度规则库 CRUD API。"""
from fastapi import APIRouter, Request, HTTPException, Query
from bidagent.schema.dimension_lib import load_dimensions
from bidagent.memory.relational_store import load_approved_dimensions, save_approved_dimension
from bidagent.models import DimensionSpec
from backend.schemas import DimensionCreate, DimensionUpdate, DimensionResponse
from bidagent.config import DB_PATH

router = APIRouter()

SEED_IDS = {f"D{i}" for i in range(1, 12)}


def _to_response(spec: DimensionSpec, source: str) -> DimensionResponse:
    return DimensionResponse(
        id=spec.id, name=spec.name, category=spec.category,
        requirement_type=spec.requirement_type, find_hints=spec.find_hints,
        locate_in=spec.locate_in, description=spec.description, source=source,
    )


@router.get("/api/dimensions")
async def list_dimensions(request: Request, source: str = Query(default="")):
    db_path = DB_PATH
    seed = load_dimensions()
    approved = load_approved_dimensions(db_path)
    seed_ids = {d.id for d in seed}
    result: list[DimensionResponse] = []
    for d in seed:
        if source and source != "seed":
            continue
        override = next((a for a in approved if a.id == d.id), None)
        result.append(_to_response(override, "user") if override else _to_response(d, "seed"))
    for a in approved:
        if a.id not in seed_ids:
            if not source or source == "user":
                result.append(_to_response(a, "user"))
    return result


@router.post("/api/dimensions", status_code=201)
async def create_dimension(body: DimensionCreate):
    db_path = DB_PATH
    import re
    all_dims = load_dimensions(extra=load_approved_dimensions(db_path))
    nums = [int(m.group(1)) for d in all_dims if (m := re.fullmatch(r"D(\d+)", d.id))]
    new_id = f"D{max(nums) + 1}" if nums else "D1"
    spec = DimensionSpec(
        id=new_id, name=body.name, category=body.category,
        requirement_type=body.requirement_type, find_hints=body.find_hints,
        locate_in=body.locate_in, description=body.description,
    )
    save_approved_dimension(spec, db_path, approved_by="web-ui")
    return _to_response(spec, "user")


@router.put("/api/dimensions/{dim_id}")
async def update_dimension(dim_id: str, body: DimensionUpdate):
    db_path = DB_PATH
    if dim_id in SEED_IDS:
        raise HTTPException(status_code=400, detail="种子维度不可直接编辑，请新增自定义维度")
    approved = load_approved_dimensions(db_path)
    existing = next((a for a in approved if a.id == dim_id), None)
    if not existing:
        raise HTTPException(status_code=404, detail="维度不存在")
    update_data = body.model_dump(exclude_unset=True)
    updated_dict = existing.model_dump()
    updated_dict.update(update_data)
    updated = DimensionSpec(**updated_dict)
    save_approved_dimension(updated, db_path, approved_by="web-ui")
    return _to_response(updated, "user")


@router.delete("/api/dimensions/{dim_id}")
async def delete_dimension(dim_id: str):
    if dim_id in SEED_IDS:
        raise HTTPException(status_code=400, detail="种子维度不可删除")
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM approved_dimensions WHERE id = ?", (dim_id,))
    conn.commit()
    conn.close()
    return {"ok": True}
