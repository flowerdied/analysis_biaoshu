import asyncio
import pytest
from backend.services.sse_manager import SSEManager

@pytest.mark.asyncio
async def test_create_queue_and_push():
    mgr = SSEManager()
    q = mgr.create_queue("task1")
    # New queue should be empty
    assert q.empty()
    mgr.push("task1", "progress", {"stage": "parsing", "percent": 10})
    item = await asyncio.wait_for(q.get(), timeout=0.5)
    assert item == {"event": "progress", "data": {"stage": "parsing", "percent": 10}}

@pytest.mark.asyncio
async def test_remove_queue():
    mgr = SSEManager()
    mgr.create_queue("task1")
    assert "task1" in mgr._queues
    mgr.remove_queue("task1")
    assert "task1" not in mgr._queues

@pytest.mark.asyncio
async def test_push_nonexistent_does_not_raise():
    mgr = SSEManager()
    # Should not raise
    mgr.push("nonexistent", "progress", {"stage": "parsing"})

@pytest.mark.asyncio
async def test_multiple_queues():
    mgr = SSEManager()
    q1 = mgr.create_queue("task1")
    q2 = mgr.create_queue("task2")
    mgr.push("task1", "event1", {"a": 1})
    mgr.push("task2", "event2", {"b": 2})
    i1 = await asyncio.wait_for(q1.get(), timeout=0.5)
    i2 = await asyncio.wait_for(q2.get(), timeout=0.5)
    assert i1["data"] == {"a": 1}
    assert i2["data"] == {"b": 2}
