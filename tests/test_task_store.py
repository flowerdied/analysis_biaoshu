import json
import tempfile
from pathlib import Path
from backend.services.task_store import TaskStore
from backend.schemas import TaskInfo

def test_create_and_get_task():
    store = TaskStore(Path(tempfile.mkdtemp()))
    t = store.create_task(["test.pdf", "other.doc"])
    assert t.task_id
    assert t.status == "queued"
    assert t.doc_names == ["test.pdf", "other.doc"]
    t2 = store.get_task(t.task_id)
    assert t2 is not None
    assert t2.task_id == t.task_id

def test_update_status():
    store = TaskStore(Path(tempfile.mkdtemp()))
    t = store.create_task(["a.pdf"])
    store.update_status(t.task_id, "running")
    t2 = store.get_task(t.task_id)
    assert t2.status == "running"

def test_set_report():
    store = TaskStore(Path(tempfile.mkdtemp()))
    t = store.create_task(["a.pdf"])
    report_data = {"doc_id": "a.pdf", "dimensions": [], "missing_dimensions": [], "conflicts": []}
    store.set_report(t.task_id, report_data, hit=5, total=11, page_count=100)
    t2 = store.get_task(t.task_id)
    assert t2.status == "completed"
    assert t2.dimension_hit == 5
    assert t2.dimension_total == 11
    assert t2.page_count == 100
    assert t2.report == report_data

def test_list_tasks():
    store = TaskStore(Path(tempfile.mkdtemp()))
    for i in range(5):
        store.create_task([f"doc{i}.pdf"])
    result = store.list_tasks(page=1, limit=3)
    assert result.total == 5
    assert len(result.tasks) == 3

def test_list_tasks_with_query():
    store = TaskStore(Path(tempfile.mkdtemp()))
    store.create_task(["aaa项目.pdf"])
    store.create_task(["bbb招标.pdf"])
    store.create_task(["ccc文件.pdf"])
    result = store.list_tasks(page=1, limit=10, q="招标")
    assert result.total == 1
    assert result.tasks[0].doc_names == ["bbb招标.pdf"]

def test_delete_task():
    store = TaskStore(Path(tempfile.mkdtemp()))
    t = store.create_task(["a.pdf"])
    assert store.delete_task(t.task_id) is True
    assert store.get_task(t.task_id) is None

def test_delete_nonexistent():
    store = TaskStore(Path(tempfile.mkdtemp()))
    assert store.delete_task("nonexistent") is False
