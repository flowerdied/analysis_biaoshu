import tempfile
from pathlib import Path
from unittest.mock import patch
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
        yield c, store, sse


def test_create_analysis_no_files(client):
    c, _, _ = client
    resp = c.post("/api/analysis")
    assert resp.status_code == 422


def test_create_analysis_with_files(client):
    c, store, _ = client
    import io
    test_file = io.BytesIO(b"fake pdf content")
    test_file.name = "test.pdf"
    # Patch run_analysis to avoid actual LLM calls in background task
    with patch.object(c.app.state.pipeline_service, 'run_analysis', return_value=None):
        resp = c.post("/api/analysis", files={"files": ("test.pdf", test_file, "application/pdf")})
    assert resp.status_code == 202
    data = resp.json()
    assert "task_id" in data
    t = store.get_task(data["task_id"])
    assert t is not None


def test_get_analysis_not_found(client):
    c, _, _ = client
    resp = c.get("/api/analysis/nonexistent")
    assert resp.status_code == 404


def test_get_analysis_found(client):
    c, store, _ = client
    t = store.create_task(["test.pdf"])
    resp = c.get(f"/api/analysis/{t.task_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["task_id"] == t.task_id
    assert data["status"] == "queued"
