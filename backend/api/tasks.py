"""任务历史 API。"""
from fastapi import APIRouter, Request, Query, HTTPException
from backend.schemas import TaskListResponse

router = APIRouter()


@router.get("/api/tasks")
async def list_tasks(
    request: Request,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    q: str = Query(default=""),
) -> TaskListResponse:
    task_store = request.app.state.task_store
    return task_store.list_tasks(page=page, limit=limit, q=q)


@router.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str, request: Request):
    task_store = request.app.state.task_store
    if not task_store.delete_task(task_id):
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"ok": True}
