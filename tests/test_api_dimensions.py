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
        yield c


def test_list_dimensions(client):
    resp = client.get("/api/dimensions")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 11
    d = data[0]
    assert "id" in d
    assert "name" in d
    assert "category" in d
    assert "find_hints" in d
    assert "source" in d


def test_filter_dimensions_by_source(client):
    resp = client.get("/api/dimensions?source=seed")
    assert resp.status_code == 200
    for d in resp.json():
        assert d["source"] == "seed"


def test_create_and_delete_dimension(client):
    new_dim = {
        "name": "测试自定义维度",
        "category": "技术",
        "requirement_type": "评分项",
        "find_hints": ["测试", "关键词"],
        "locate_in": ["技术规范"],
    }
    resp = client.post("/api/dimensions", json=new_dim)
    assert resp.status_code == 201
    created = resp.json()
    assert created["name"] == "测试自定义维度"
    assert created["source"] == "user"

    resp = client.delete(f"/api/dimensions/{created['id']}")
    assert resp.status_code == 200


def test_cannot_delete_seed_dimension(client):
    resp = client.delete("/api/dimensions/D1")
    assert resp.status_code == 400


def test_update_dimension(client):
    new_dim = {
        "name": "待更新维度", "category": "技术",
        "requirement_type": "信息性", "find_hints": ["旧词"], "locate_in": ["旧章节"],
    }
    resp = client.post("/api/dimensions", json=new_dim)
    dim_id = resp.json()["id"]

    update = {"name": "更新后的维度", "find_hints": ["新词1", "新词2"]}
    resp = client.put(f"/api/dimensions/{dim_id}", json=update)
    assert resp.status_code == 200
    assert resp.json()["name"] == "更新后的维度"
    assert resp.json()["find_hints"] == ["新词1", "新词2"]

    client.delete(f"/api/dimensions/{dim_id}")
