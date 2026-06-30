"""SSE 连接管理器 — 每个 task_id 一个 asyncio.Queue，支持跨协程推送。"""
import asyncio
from typing import Dict


class SSEManager:
    def __init__(self):
        self._queues: Dict[str, asyncio.Queue] = {}

    def create_queue(self, task_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._queues[task_id] = q
        return q

    def push(self, task_id: str, event: str, data: dict):
        q = self._queues.get(task_id)
        if q:
            q.put_nowait({"event": event, "data": data})

    def remove_queue(self, task_id: str):
        self._queues.pop(task_id, None)
