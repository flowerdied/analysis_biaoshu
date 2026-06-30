"""SSE 端点 — Server-Sent Events 进度推送。"""
import json
import asyncio
from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse
from backend.services.sse_manager import SSEManager

router = APIRouter()


async def sse_event_generator(task_id: str, sse_manager: SSEManager, request: Request):
    q = sse_manager.create_queue(task_id)
    try:
        while True:
            if await request.is_disconnected():
                break
            try:
                item = await asyncio.wait_for(q.get(), timeout=15.0)
            except asyncio.TimeoutError:
                yield {"event": "heartbeat", "data": ""}
                continue
            yield {
                "event": item["event"],
                "data": json.dumps(item["data"], ensure_ascii=False),
            }
            if item["event"] in ("complete", "error"):
                break
    finally:
        sse_manager.remove_queue(task_id)


@router.get("/api/analysis/{task_id}/sse")
async def stream_progress(task_id: str, request: Request):
    sse_manager: SSEManager = request.app.state.sse_manager
    return EventSourceResponse(sse_event_generator(task_id, sse_manager, request))
