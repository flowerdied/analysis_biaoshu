# tests/test_pipeline_service.py
import asyncio
import json
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest
from backend.services.pipeline_service import PipelineService
from backend.services.sse_manager import SSEManager
from backend.services.task_store import TaskStore
from backend.schemas import FeedbackRequest


@pytest.mark.asyncio
async def test_run_analysis_propagates_callback():
    """Verify analysis propagates progress via SSE."""
    sse = SSEManager()
    store = TaskStore(Path(tempfile.mkdtemp()))
    t = store.create_task(["fake.pdf"])
    q = sse.create_queue(t.task_id)

    svc = PipelineService(llm=None, db_path=":memory:", sse_manager=sse, task_store=store)

    fake_report = MagicMock()
    fake_report.dimensions = []
    fake_report.missing_dimensions = []
    fake_report.conflicts = []
    fake_report.summary = ""
    fake_report.model_dump.return_value = {"dimensions": [], "missing_dimensions": [], "conflicts": [], "hidden_dimensions": []}

    with patch("bidagent.pipeline.analyze", return_value=fake_report) as mock_analyze:
        await svc.run_analysis(t.task_id, ["fake.pdf"], out_dir=None)

        mock_analyze.assert_called_once()
        call_kwargs = mock_analyze.call_args.kwargs
        assert "progress_callback" in call_kwargs
        assert callable(call_kwargs["progress_callback"])

        # Collect SSE events from queue
        events = []
        while not q.empty():
            events.append(q.get_nowait())
        assert len(events) > 0

    t2 = store.get_task(t.task_id)
    assert t2.status == "completed"


@pytest.mark.asyncio
async def test_run_analysis_error_sets_task_failed():
    sse = SSEManager()
    store = TaskStore(Path(tempfile.mkdtemp()))
    t = store.create_task(["bad.pdf"])
    svc = PipelineService(llm=None, db_path=":memory:", sse_manager=sse, task_store=store)

    with patch("bidagent.pipeline.analyze", side_effect=RuntimeError("解析失败")):
        with pytest.raises(RuntimeError):
            await svc.run_analysis(t.task_id, ["bad.pdf"], out_dir=None)

    t2 = store.get_task(t.task_id)
    assert t2.status == "failed"
    assert "解析失败" in t2.error


@pytest.mark.asyncio
async def test_apply_feedback_returns_patterns():
    sse = SSEManager()
    store = TaskStore(Path(tempfile.mkdtemp()))
    t = store.create_task(["fake.pdf"])
    mock_llm = MagicMock()
    svc = PipelineService(llm=mock_llm, db_path=":memory:", sse_manager=sse, task_store=store)

    fake_pattern = MagicMock()
    fake_pattern.dimension_name = "测试"
    fake_pattern.find_hints = ["a"]
    fake_pattern.locate_in = ["b"]
    fake_pattern.reason = "c"

    with patch("bidagent.pipeline.apply_feedback", return_value=[fake_pattern]):
        patterns, status = svc.apply_feedback(
            task_id=t.task_id,
            feedback=FeedbackRequest(
                wrong=[{"dim_id": "D1", "reason": "错了"}],
                missed=[{"name": "新维度", "category": "资格", "requirement_type": "实质性", "find_hints": ["x"], "locate_in": ["y"]}]
            )
        )
        assert status == "ok"
        assert len(patterns) == 1
        assert patterns[0].dimension_name == "测试"
