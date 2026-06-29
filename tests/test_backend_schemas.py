import pytest
from backend.schemas import (
    TaskInfo, AnalysisCreateResponse, FeedbackRequest,
    DimensionCreate, DimensionUpdate, PatternApproveRequest,
    SSEProgressEvent,
)


def test_task_info_defaults():
    t = TaskInfo(task_id="abc", doc_names=["test.pdf"])
    assert t.task_id == "abc"
    assert t.status == "queued"
    assert t.doc_names == ["test.pdf"]
    assert t.error is None
    assert t.report is None


def test_task_info_serialization():
    t = TaskInfo(task_id="abc", doc_names=["test.pdf"], status="completed")
    d = t.model_dump()
    assert d["task_id"] == "abc"
    assert d["status"] == "completed"


def test_feedback_request_validation():
    fb = FeedbackRequest(
        wrong=[{"dim_id": "D1", "reason": "提取值不对"}],
        missed=[{
            "name": "联合体投标",
            "category": "资格",
            "requirement_type": "实质性",
            "find_hints": ["联合体", "牵头方"],
            "locate_in": ["投标人须知"],
        }]
    )
    assert len(fb.wrong) == 1
    assert fb.wrong[0].dim_id == "D1"
    assert len(fb.missed) == 1
    assert fb.missed[0].name == "联合体投标"


def test_dimension_create_validation():
    d = DimensionCreate(
        name="绿色施工要求",
        category="技术",
        requirement_type="评分项",
        find_hints=["环保", "绿色建筑", "节能减排"],
        locate_in=["技术规范"],
    )
    assert d.name == "绿色施工要求"
    assert d.category == "技术"


def test_sse_progress_event():
    e = SSEProgressEvent(stage="parsing", message="解析中", percent=10)
    d = e.model_dump()
    assert d["stage"] == "parsing"
    assert d["message"] == "解析中"
    assert d["percent"] == 10.0


def test_sse_progress_event_optional_dimension():
    e = SSEProgressEvent(stage="extracting", message="提取 D1", percent=30, dimension="D1")
    d = e.model_dump()
    assert d["dimension"] == "D1"


def test_pattern_approve_request():
    r = PatternApproveRequest(approved=[0, 2], rejected=[1])
    assert r.approved == [0, 2]
    assert r.rejected == [1]
