import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
import os
os.environ["BIDAGENT_API_KEY"] = "test-key"

from backend.main import create_app
from backend.services.task_store import TaskStore
from backend.services.sse_manager import SSEManager

@pytest.fixture
def client():
    store = TaskStore(Path(tempfile.mkdtemp()))
    sse = SSEManager()
    app = create_app(task_store=store, sse_manager=sse)
    with TestClient(app) as c:
        yield c, store

def test_list_tasks_empty(client):
    c, _ = client
    resp = c.get("/api/tasks")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["tasks"] == []

def test_list_tasks_with_data(client):
    c, store = client
    store.create_task(["a.pdf"])
    store.create_task(["b.doc"])
    resp = c.get("/api/tasks")
    data = resp.json()
    assert data["total"] == 2

def test_list_tasks_pagination(client):
    c, store = client
    for i in range(10):
        store.create_task([f"doc{i}.pdf"])
    resp = c.get("/api/tasks?page=1&limit=3")
    data = resp.json()
    assert len(data["tasks"]) == 3
    assert data["total"] == 10

def test_delete_task(client):
    c, store = client
    t = store.create_task(["to_delete.pdf"])
    resp = c.delete(f"/api/tasks/{t.task_id}")
    assert resp.status_code == 200
    assert store.get_task(t.task_id) is None
