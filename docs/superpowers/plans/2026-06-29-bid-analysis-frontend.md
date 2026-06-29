# 标书分析系统前端 — 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建 Web 前端（FastAPI + React + SSE），实现标书上传分析、维度报告展示、逐维度反馈迭代。

**Architecture:** FastAPI 层以库调用方式包裹现有 bidagent pipeline（不修改核心逻辑），通过 SSE 实时推送进度。React 前端通过 React Query 管理服务端状态，EventSource 消费进度流。pipeline.analyze() 新增可选 progress_callback 参数以发射阶段事件。

**Tech Stack:** Python 3.11+ / FastAPI / uvicorn / React 18 / TypeScript / Vite / shadcn-ui / Tailwind CSS / React Router v6 / TanStack Query

---

## Part A: FastAPI 后端

### Task A1: 修改 pipeline.analyze() 支持 progress_callback

**Files:**
- Modify: `src/bidagent/pipeline.py:19-69`

- [ ] **Step 1: 在 analyze() 签名中添加 progress_callback 参数，在各阶段节点调用它**

修改 `src/bidagent/pipeline.py`，将 `analyze` 函数签名改为：

```python
import logging
from typing import Callable
from pathlib import Path
from bidagent.models import Report, DimensionFinding, Feedback, CandidatePattern
from bidagent.llm.client import LLMClient
from bidagent.memory.feedback_store import extract_candidate_patterns
from bidagent.config import DB_PATH, OUTPUT_DIR
from bidagent.parsing.router import parse_file
from bidagent.parsing.chunker import split_chunks
from bidagent.schema.dimension_lib import load_dimensions
from bidagent.memory.relational_store import load_approved_dimensions
from bidagent.extraction.router import route_chunks_to_dimensions, chunk_map
from bidagent.extraction.extractor import extract_from_chunks
from bidagent.extraction.reducer import reduce_findings
from bidagent.audit.critic import audit_report
from bidagent import persistence

logger = logging.getLogger(__name__)

def analyze(
    paths: list[str],
    llm: LLMClient,
    *,
    enable_ocr: bool = False,
    db_path: str = DB_PATH,
    out_dir: str | None = None,
    progress_callback: Callable[[str, str, float], None] | None = None,
) -> Report:
    def _progress(stage: str, message: str, percent: float):
        if progress_callback:
            try:
                progress_callback(stage, message, percent)
            except Exception:
                pass  # 回调异常不中断分析

    _progress("parsing", "正在解析文档...", 5)

    # 1) 解析所有文件 → chunks(带页码/章节)。单个文件解析失败不影响其余。
    all_chunks = []
    names: list[str] = []
    for i, path in enumerate(paths):
        doc_id = f"doc{i}"
        try:
            chunks = parse_file(path, doc_id, enable_ocr=enable_ocr)
        except Exception as e:
            logger.warning("解析失败,跳过 %s: %s", path, e)
            continue
        logger.info("解析 %s → %d chunks", Path(path).name, len(chunks))
        all_chunks.extend(chunks)
        names.append(Path(path).name)
    all_chunks = split_chunks(all_chunks)
    logger.info("合计 %d chunks(切分后)", len(all_chunks))
    _progress("parsing", f"解析完成，共 {len(all_chunks)} 个文本块", 15)

    # 2) 维度库 = YAML 种子 + 人工审查通过项
    dimensions = load_dimensions(extra=load_approved_dimensions(db_path))
    _progress("extracting", f"加载 {len(dimensions)} 个维度规则", 20)

    # 3) Tier1 路由:维度 ↔ chunk
    routing = route_chunks_to_dimensions(all_chunks, dimensions)
    _progress("extracting", "正在提取维度内容...", 30)

    # 4) Tier2 提取(map)→ 归并去重 + 冲突(reduce)
    findings = extract_from_chunks(routing, chunk_map(all_chunks), dimensions, llm)
    _progress("extracting", f"提取完成，共 {len(findings)} 条发现", 60)
    merged, conflicts = reduce_findings(findings)
    logger.info("提取 %d 条 finding → 归并 %d 维度, %d 冲突", len(findings), len(merged), len(conflicts))
    _progress("reducing", "合并结果与冲突检测完成", 75)

    # 5) 未命中任何 chunk 的维度 → 视为缺失
    missing = [d.id for d in dimensions if not routing.get(d.id)]
    report = Report(
        doc_id=",".join(names) if names else ",".join(f"doc{i}" for i in range(len(paths))),
        dimensions=merged, missing_dimensions=missing, conflicts=conflicts,
    )
    # 6) Critic 审计
    _progress("auditing", "正在审计证据可靠性...", 85)
    report = audit_report(report, all_chunks, dimensions, llm, routing=routing)
    _progress("auditing", "审计完成", 95)

    # 7)(可选)持久化中间产物
    if out_dir:
        run_dir = persistence.make_run_dir(out_dir, names or [Path(p).name for p in paths])
        artifacts = persistence.dump_artifacts(all_chunks, report, run_dir)
        logger.info("中间产物已落盘 → %s", run_dir)
        report.summary = str(run_dir)

    _progress("complete", "分析完成", 100)
    return report
```

- [ ] **Step 2: 运行已有测试确认不破坏现有行为**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/ -x -q
```

Expected: 所有现有测试通过（progress_callback 默认为 None，行为不变）

- [ ] **Step 3: 提交**

```bash
git add src/bidagent/pipeline.py
git commit -m "feat: add progress_callback to pipeline.analyze() for SSE streaming"
```

---

### Task A2: 创建 backend 项目骨架 + schemas

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/schemas.py`
- Create: `tests/test_backend_schemas.py`

- [ ] **Step 1: 编写 schemas 测试**

```python
# tests/test_backend_schemas.py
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
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_backend_schemas.py -v
```

Expected: FAIL (backend.schemas 模块不存在)

- [ ] **Step 3: 编写 backend/requirements.txt**

```
fastapi>=0.110
uvicorn[standard]>=0.29
python-multipart>=0.0.9
```

- [ ] **Step 4: 编写 backend/schemas.py**

```python
"""FastAPI 层的 Pydantic 模型（请求/响应），与 bidagent.models 互补。"""
from typing import Optional, Literal
from pydantic import BaseModel, Field


# ---- 分析任务 ----

class AnalysisCreateResponse(BaseModel):
    task_id: str
    status: Literal["queued"] = "queued"


class TaskInfo(BaseModel):
    task_id: str
    status: Literal["queued", "running", "completed", "failed"]
    doc_names: list[str]
    created_at: str
    page_count: int = 0
    dimension_hit: int = 0
    dimension_total: int = 0
    report: Optional[dict] = None
    error: Optional[str] = None


class TaskListResponse(BaseModel):
    tasks: list[TaskInfo]
    total: int
    page: int
    limit: int


# ---- SSE 进度事件 ----

class SSEProgressEvent(BaseModel):
    stage: Literal["parsing", "extracting", "reducing", "auditing", "complete"]
    message: str
    percent: float
    dimension: Optional[str] = None


# ---- 反馈 ----

class WrongDimensionItem(BaseModel):
    dim_id: str
    reason: str = ""


class MissedDimensionItem(BaseModel):
    name: str
    category: str
    requirement_type: Literal["实质性", "评分项", "信息性"] = "信息性"
    find_hints: list[str] = Field(default_factory=list)
    locate_in: list[str] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    wrong: list[WrongDimensionItem] = Field(default_factory=list)
    missed: list[MissedDimensionItem] = Field(default_factory=list)


class CandidatePatternResponse(BaseModel):
    index: int
    dimension_name: str
    find_hints: list[str]
    locate_in: list[str]
    reason: str


class PatternsResponse(BaseModel):
    patterns: list[CandidatePatternResponse]


class PatternApproveRequest(BaseModel):
    approved: list[int] = Field(default_factory=list)
    rejected: list[int] = Field(default_factory=list)


# ---- 维度管理 ----

class DimensionCreate(BaseModel):
    name: str
    category: str
    requirement_type: Literal["实质性", "评分项", "信息性"] = "信息性"
    find_hints: list[str] = Field(default_factory=list)
    locate_in: list[str] = Field(default_factory=list)
    description: str = ""


class DimensionUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    requirement_type: Optional[Literal["实质性", "评分项", "信息性"]] = None
    find_hints: Optional[list[str]] = None
    locate_in: Optional[list[str]] = None
    description: Optional[str] = None


class DimensionResponse(BaseModel):
    id: str
    name: str
    category: str
    requirement_type: str
    find_hints: list[str]
    locate_in: list[str]
    description: str
    source: Literal["seed", "user"]
```

- [ ] **Step 5: 运行测试确认通过**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_backend_schemas.py -v
```

Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add backend/requirements.txt backend/schemas.py tests/test_backend_schemas.py
git commit -m "feat: add backend schemas with Pydantic models"
```

---

### Task A3: TaskStore（任务元数据持久化）

**Files:**
- Create: `backend/services/task_store.py`
- Create: `tests/test_task_store.py`

- [ ] **Step 1: 编写 task_store 测试**

```python
# tests/test_task_store.py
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
    # 可以从存储中读取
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
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_task_store.py -v
```

Expected: FAIL

- [ ] **Step 3: 编写 backend/services/__init__.py**（空文件，使 services 成为包）

```python
# backend/services/__init__.py
```

- [ ] **Step 4: 编写 backend/services/task_store.py**

```python
"""任务元数据持久化 — JSON 文件存储，简单可靠。"""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from backend.schemas import TaskInfo, TaskListResponse


class TaskStore:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._index_path = self.data_dir / "_tasks_index.json"
        self._tasks: dict[str, TaskInfo] = {}
        self._load_index()

    def _load_index(self):
        if self._index_path.exists():
            raw = json.loads(self._index_path.read_text(encoding="utf-8"))
            self._tasks = {k: TaskInfo(**v) for k, v in raw.items()}

    def _save_index(self):
        raw = {k: v.model_dump() for k, v in self._tasks.items()}
        self._index_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")

    def create_task(self, doc_names: list[str]) -> TaskInfo:
        task_id = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).isoformat()
        t = TaskInfo(task_id=task_id, doc_names=doc_names, created_at=now, status="queued")
        self._tasks[task_id] = t
        self._save_index()
        return t

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        return self._tasks.get(task_id)

    def update_status(self, task_id: str, status: str):
        if task_id in self._tasks:
            self._tasks[task_id].status = status
            self._save_index()

    def set_report(self, task_id: str, report: dict, hit: int, total: int, page_count: int):
        if task_id in self._tasks:
            t = self._tasks[task_id]
            t.status = "completed"
            t.report = report
            t.dimension_hit = hit
            t.dimension_total = total
            t.page_count = page_count
            self._save_index()

    def set_error(self, task_id: str, error: str):
        if task_id in self._tasks:
            t = self._tasks[task_id]
            t.status = "failed"
            t.error = error
            self._save_index()

    def list_tasks(self, page: int = 1, limit: int = 20, q: str = "") -> TaskListResponse:
        tasks = list(self._tasks.values())
        tasks.sort(key=lambda t: t.created_at, reverse=True)
        if q:
            q_lower = q.lower()
            tasks = [t for t in tasks if any(q_lower in name.lower() for name in t.doc_names)]
        total = len(tasks)
        start = (page - 1) * limit
        end = start + limit
        return TaskListResponse(tasks=tasks[start:end], total=total, page=page, limit=limit)

    def delete_task(self, task_id: str) -> bool:
        if task_id in self._tasks:
            del self._tasks[task_id]
            self._save_index()
            return True
        return False
```

- [ ] **Step 5: 运行测试确认通过**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_task_store.py -v
```

Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add backend/services/__init__.py backend/services/task_store.py tests/test_task_store.py
git commit -m "feat: add TaskStore for analysis task metadata persistence"
```

---

### Task A4: SSEManager（SSE 连接管理）

**Files:**
- Create: `backend/services/sse_manager.py`
- Create: `tests/test_sse_manager.py`

- [ ] **Step 1: 编写 sse_manager 测试**

```python
# tests/test_sse_manager.py
import asyncio
import pytest
from backend.services.sse_manager import SSEManager

@pytest.mark.asyncio
async def test_create_queue_and_push():
    mgr = SSEManager()
    q = mgr.create_queue("task1")
    assert not q.empty()  # 创建时队列为空
    # 清空初始
    try:
        q.get_nowait()
    except asyncio.QueueEmpty:
        pass
    # 现在应该为空
    assert q.empty()
    mgr.push("task1", "progress", {"stage": "parsing", "percent": 10})
    item = await asyncio.wait_for(q.get(), timeout=0.1)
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
    # 不应抛出异常
    mgr.push("nonexistent", "progress", {"stage": "parsing"})

@pytest.mark.asyncio
async def test_multiple_queues():
    mgr = SSEManager()
    q1 = mgr.create_queue("task1")
    q2 = mgr.create_queue("task2")
    # 清空初始(create_queue 不放入任何东西，但 asyncio.Queue() 初始为空)
    mgr.push("task1", "event1", {"a": 1})
    mgr.push("task2", "event2", {"b": 2})
    i1 = await asyncio.wait_for(q1.get(), timeout=0.1)
    i2 = await asyncio.wait_for(q2.get(), timeout=0.1)
    assert i1["data"] == {"a": 1}
    assert i2["data"] == {"b": 2}
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_sse_manager.py -v
```

Expected: FAIL

- [ ] **Step 3: 编写 backend/services/sse_manager.py**

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_sse_manager.py -v
```

Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/services/sse_manager.py tests/test_sse_manager.py
git commit -m "feat: add SSEManager for per-task SSE event queues"
```

---

### Task A5: PipelineService（封装 pipeline 为异步服务）

**Files:**
- Create: `backend/services/pipeline_service.py`
- Create: `tests/test_pipeline_service.py`

- [ ] **Step 1: 编写 pipeline_service 测试**

```python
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
    """验证分析过程中 SSE 事件被正确推送。"""
    sse = SSEManager()
    store = TaskStore(Path(tempfile.mkdtemp()))
    t = store.create_task(["fake.pdf"])
    q = sse.create_queue(t.task_id)

    svc = PipelineService(llm=None, db_path=":memory:", sse_manager=sse, task_store=store)

    # 模拟 analyze 调用
    fake_report = MagicMock()
    fake_report.dimensions = []
    fake_report.missing_dimensions = []
    fake_report.conflicts = []
    fake_report.summary = ""
    fake_report.model_dump.return_value = {"dimensions": [], "missing_dimensions": [], "conflicts": []}

    with patch("bidagent.pipeline.analyze", return_value=fake_report) as mock_analyze:
        await svc.run_analysis(t.task_id, ["fake.pdf"], out_dir=None)

        mock_analyze.assert_called_once()
        # verify progress_callback was passed
        call_kwargs = mock_analyze.call_args.kwargs
        assert "progress_callback" in call_kwargs
        assert callable(call_kwargs["progress_callback"])

        # 回调应该推送了 SSE 事件
        # 收集队列中的事件
        events = []
        while not q.empty():
            events.append(q.get_nowait())
        # 至少应该有 parsing 开始事件
        assert len(events) > 0

    # 验证任务状态已更新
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
    svc = PipelineService(llm=None, db_path=":memory:", sse_manager=sse, task_store=store)

    fake_patterns = [
        MagicMock(dimension_name="测试", find_hints=["a"], locate_in=["b"], reason="c",
                  model_dump=MagicMock(return_value={"dimension_name": "测试", "find_hints": ["a"], "locate_in": ["b"], "reason": "c"}))
    ]
    with patch("bidagent.pipeline.apply_feedback", return_value=fake_patterns):
        patterns = svc.apply_feedback(
            task_id=t.task_id,
            feedback=FeedbackRequest(
                wrong=[{"dim_id": "D1", "reason": "错了"}],
                missed=[{"name": "新维度", "category": "资格", "requirement_type": "实质性", "find_hints": ["x"], "locate_in": ["y"]}]
            )
        )
        assert len(patterns) == 1
        assert patterns[0].dimension_name == "测试"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_pipeline_service.py -v
```

Expected: FAIL

- [ ] **Step 3: 编写 backend/services/pipeline_service.py**

```python
"""Pipeline 异步服务 — 将同步 pipeline 包装为可后台运行的异步任务。"""
import asyncio
import logging
from pathlib import Path
from bidagent import pipeline
from bidagent.models import Feedback, CandidatePattern, DimensionSpec
from bidagent.memory.relational_store import save_approved_dimension
from bidagent.memory.vector_store import ExperienceStore
from bidagent.schema.dimension_lib import load_dimensions
from bidagent.config import VECTOR_DIR
from backend.services.sse_manager import SSEManager
from backend.services.task_store import TaskStore
from backend.schemas import FeedbackRequest, CandidatePatternResponse

logger = logging.getLogger(__name__)


class PipelineService:
    def __init__(self, llm, db_path: str, sse_manager: SSEManager, task_store: TaskStore):
        self.llm = llm
        self.db_path = db_path
        self.sse = sse_manager
        self.task_store = task_store

    async def run_analysis(self, task_id: str, file_paths: list[str], out_dir: str | None):
        """在 executor 中运行同步 analyze，通过 SSE 推送进度。"""
        self.task_store.update_status(task_id, "running")

        def progress_callback(stage: str, message: str, percent: float):
            self.sse.push(task_id, "progress", {
                "stage": stage, "message": message, "percent": percent
            })

        def _run():
            return pipeline.analyze(
                file_paths, self.llm,
                db_path=self.db_path,
                out_dir=out_dir,
                progress_callback=progress_callback,
            )

        loop = asyncio.get_event_loop()
        try:
            report = await loop.run_in_executor(None, _run)
        except Exception as e:
            logger.exception("分析任务 %s 失败", task_id)
            self.sse.push(task_id, "error", {"message": str(e)})
            self.task_store.set_error(task_id, str(e))
            raise

        # 统计命中数
        hit = sum(1 for d in report.dimensions if d.found)
        total = len(report.dimensions) + len(report.missing_dimensions)
        # 估算页数（从 evidence 中取最大页码）
        max_page = 0
        for d in report.dimensions:
            for e in d.evidence:
                if e.page > max_page:
                    max_page = e.page

        report_dict = report.model_dump()
        self.task_store.set_report(task_id, report_dict, hit=hit, total=total, page_count=max_page)
        self.sse.push(task_id, "complete", {"task_id": task_id})
        return report

    def apply_feedback(self, task_id: str, feedback: FeedbackRequest) -> list[CandidatePatternResponse]:
        """处理用户反馈，返回 LLM 提炼的候选模式。"""
        fb = Feedback(
            doc_id=task_id,
            missed_dimensions=[m.name for m in feedback.missed],
            wrong_dimensions=[w.dim_id for w in feedback.wrong],
            raw="\n".join(
                [f"错误: {w.dim_id} - {w.reason}" for w in feedback.wrong] +
                [f"遗漏: {m.name} ({m.category})" for m in feedback.missed]
            )
        )
        patterns = pipeline.apply_feedback(fb, self.llm)
        return [
            CandidatePatternResponse(
                index=i,
                dimension_name=p.dimension_name,
                find_hints=p.find_hints,
                locate_in=p.locate_in,
                reason=p.reason,
            )
            for i, p in enumerate(patterns)
        ]

    def approve_pattern(
        self, pattern: CandidatePatternResponse, approved: bool
    ):
        """批准/拒绝候选模式。批准 → SQLite，拒绝 → ChromaDB。"""
        if approved:
            dims = load_dimensions()
            nums = []
            import re
            for d in dims:
                m = re.fullmatch(r"D(\d+)", d.id)
                if m:
                    nums.append(int(m.group(1)))
            # 也检查 approved_dimensions 中的编号
            from bidagent.memory.relational_store import load_approved_dimensions
            for d in load_approved_dimensions(self.db_path):
                m = re.fullmatch(r"D(\d+)", d.id)
                if m:
                    nums.append(int(m.group(1)))
            next_id = f"D{max(nums) + 1}" if nums else "D1"

            spec = DimensionSpec(
                id=next_id,
                name=pattern.dimension_name,
                category="反馈",
                requirement_type="信息性",
                find_hints=pattern.find_hints,
                locate_in=pattern.locate_in,
                description=pattern.reason,
            )
            save_approved_dimension(spec, self.db_path, approved_by="web-feedback")
        else:
            store = ExperienceStore(VECTOR_DIR)
            store.add_experience(
                f"[未通过反馈] {pattern.dimension_name}: {pattern.reason}",
                {"dimension_name": pattern.dimension_name},
            )
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_pipeline_service.py -v
```

Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/services/pipeline_service.py tests/test_pipeline_service.py
git commit -m "feat: add PipelineService wrapping pipeline with async + SSE"
```

---

### Task A6: FastAPI 端点 — 分析 + SSE

**Files:**
- Create: `backend/api/__init__.py`
- Create: `backend/api/analysis.py`
- Create: `backend/api/sse.py`
- Create: `tests/test_api_analysis.py`

- [ ] **Step 1: 编写 API 测试**

```python
# tests/test_api_analysis.py
import asyncio
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest
from fastapi.testclient import TestClient

# 在导入 app 之前设置环境变量避免 LLM 初始化
import os
os.environ["BIDAGENT_API_KEY"] = "test-key"

from backend.main import create_app
from backend.services.task_store import TaskStore
from backend.services.sse_manager import SSEManager

@pytest.fixture
def client():
    task_store = TaskStore(Path(tempfile.mkdtemp()))
    sse_manager = SSEManager()
    app = create_app(task_store=task_store, sse_manager=sse_manager)
    with TestClient(app) as c:
        yield c, task_store, sse_manager

def test_create_analysis_no_files(client):
    c, _, _ = client
    resp = c.post("/api/analysis")
    assert resp.status_code == 422  # 缺少文件

def test_create_analysis_with_files(client):
    c, store, _ = client
    # 创建测试文件
    import io
    test_file = io.BytesIO(b"fake pdf content")
    test_file.name = "test.pdf"
    resp = c.post("/api/analysis", files={"files": ("test.pdf", test_file, "application/pdf")})
    assert resp.status_code == 202
    data = resp.json()
    assert "task_id" in data
    assert data["status"] == "queued"
    # 确认任务已创建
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

def test_sse_endpoint_returns_stream(client):
    c, _, sse_mgr = client
    # 创建队列和任务
    from backend.services.task_store import TaskStore
    # 需要让 SSE 端点能访问到
    # SSE 测试使用 TestClient 的 stream 模式
    task_id = "test123"
    sse_mgr.create_queue(task_id)
    sse_mgr.push(task_id, "progress", {"stage": "parsing", "message": "测试", "percent": 50})

    with c.stream("GET", f"/api/analysis/{task_id}/sse") as response:
        assert response.status_code == 200
        # 读取 SSE 流的一行
        chunk = response.iter_lines().__next__()
        assert "event: progress" in chunk or "data:" in chunk
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_api_analysis.py -v
```

Expected: FAIL

- [ ] **Step 3: 编写 backend/api/__init__.py**

```python
# backend/api/__init__.py
```

- [ ] **Step 4: 编写 backend/api/sse.py**

```python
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
                # 发送心跳保持连接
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
```

- [ ] **Step 5: 编写 backend/api/analysis.py**

```python
"""分析任务 API — 上传、查询、反馈。"""
import os
import shutil
import tempfile
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Request, HTTPException, BackgroundTasks
from backend.schemas import (
    AnalysisCreateResponse, TaskInfo, FeedbackRequest, PatternsResponse, PatternApproveRequest,
)
from backend.services.pipeline_service import PipelineService

router = APIRouter()


def _get_services(request: Request):
    return request.app.state.task_store, request.app.state.sse_manager, request.app.state.pipeline_service


@router.post("/api/analysis", status_code=202)
async def create_analysis(
    request: Request,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
):
    task_store, sse_manager, pipeline_svc = _get_services(request)

    # 保存上传文件到临时目录
    tmp_dir = Path(tempfile.mkdtemp(prefix="bidagent_upload_"))
    file_paths: list[str] = []
    doc_names: list[str] = []
    for f in files:
        safe_name = Path(f.filename).name if f.filename else "upload.bin"
        dest = tmp_dir / safe_name
        content = await f.read()
        dest.write_bytes(content)
        file_paths.append(str(dest))
        doc_names.append(safe_name)

    # 输出目录
    out_dir = os.environ.get("BIDAGENT_OUTPUT_DIR", "output")

    # 创建任务
    task = task_store.create_task(doc_names)

    # 后台运行分析
    background_tasks.add_task(
        _run_analysis_bg, pipeline_svc, task.task_id, file_paths, out_dir, tmp_dir
    )

    return AnalysisCreateResponse(task_id=task.task_id)


async def _run_analysis_bg(pipeline_svc: PipelineService, task_id: str, file_paths: list[str], out_dir: str, tmp_dir: Path):
    try:
        await pipeline_svc.run_analysis(task_id, file_paths, out_dir)
    except Exception:
        pass  # 错误已在 pipeline_service 中处理
    finally:
        # 清理临时上传文件
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.get("/api/analysis/{task_id}")
async def get_analysis(task_id: str, request: Request) -> TaskInfo:
    task_store, _, _ = _get_services(request)
    task = task_store.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.post("/api/analysis/{task_id}/feedback")
async def submit_feedback(task_id: str, feedback: FeedbackRequest, request: Request) -> PatternsResponse:
    _, _, pipeline_svc = _get_services(request)
    patterns = pipeline_svc.apply_feedback(task_id, feedback)
    # 暂存 patterns 供后续 approve/reject
    request.app.state._pending_patterns = getattr(request.app.state, '_pending_patterns', {})
    request.app.state._pending_patterns[task_id] = patterns
    return PatternsResponse(patterns=patterns)


@router.get("/api/analysis/{task_id}/patterns")
async def get_patterns(task_id: str, request: Request) -> PatternsResponse:
    pending = getattr(request.app.state, '_pending_patterns', {})
    patterns = pending.get(task_id, [])
    return PatternsResponse(patterns=patterns)


@router.post("/api/analysis/{task_id}/patterns/approve")
async def approve_patterns(task_id: str, body: PatternApproveRequest, request: Request):
    _, _, pipeline_svc = _get_services(request)
    pending = getattr(request.app.state, '_pending_patterns', {})
    patterns = pending.get(task_id, [])
    for idx in body.approved:
        if 0 <= idx < len(patterns):
            pipeline_svc.approve_pattern(patterns[idx], approved=True)
    for idx in body.rejected:
        if 0 <= idx < len(patterns):
            pipeline_svc.approve_pattern(patterns[idx], approved=False)
    # 清理已处理的 patterns
    pending.pop(task_id, None)
    return {"ok": True}
```

- [ ] **Step 6: 编写 backend/main.py**

```python
"""FastAPI 应用入口。"""
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api import analysis, sse as sse_api
from backend.api import dimensions, tasks as tasks_api
from backend.services.task_store import TaskStore
from backend.services.sse_manager import SSEManager
from backend.services.pipeline_service import PipelineService
from bidagent.llm.client import OpenAICompatibleClient
from bidagent.config import MODEL_MAP, API_BASE, API_KEY, DB_PATH


def create_app(
    task_store: TaskStore | None = None,
    sse_manager: SSEManager | None = None,
) -> FastAPI:
    app = FastAPI(title="标书分析系统", version="0.1.0")

    # CORS — 开发时允许前端跨域
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:3000", "*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 初始化服务（依赖注入到 app.state）
    app.state.task_store = task_store or TaskStore(Path("output"))
    app.state.sse_manager = sse_manager or SSEManager()

    # LLM 客户端
    llm = None
    if API_KEY:
        try:
            llm = OpenAICompatibleClient(MODEL_MAP, API_BASE, API_KEY)
        except Exception:
            pass
    app.state.llm = llm

    app.state.pipeline_service = PipelineService(
        llm=llm,
        db_path=DB_PATH,
        sse_manager=app.state.sse_manager,
        task_store=app.state.task_store,
    )

    # 注册路由
    app.include_router(analysis.router)
    app.include_router(sse_api.router)
    app.include_router(dimensions.router)
    app.include_router(tasks_api.router)

    return app


app = create_app()
```

- [ ] **Step 7: 更新 backend/requirements.txt 加入 sse-starlette**

```
fastapi>=0.110
uvicorn[standard]>=0.29
python-multipart>=0.0.9
sse-starlette>=1.8
```

- [ ] **Step 8: 运行测试确认通过**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_api_analysis.py -v
```

Expected: PASS (部分测试可能需要调整 mock)

- [ ] **Step 9: 提交**

```bash
git add backend/ tests/test_api_analysis.py
git commit -m "feat: add analysis + SSE API endpoints"
```

---

### Task A7: FastAPI 端点 — 维度管理

**Files:**
- Create: `backend/api/dimensions.py`
- Create: `tests/test_api_dimensions.py`

- [ ] **Step 1: 编写维度 API 测试**

```python
# tests/test_api_dimensions.py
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
    # 至少有 11 个种子维度
    assert len(data) >= 11
    # 检查结构
    d = data[0]
    assert "id" in d
    assert "name" in d
    assert "category" in d
    assert "find_hints" in d
    assert "source" in d

def test_filter_dimensions_by_source(client):
    resp = client.get("/api/dimensions?source=seed")
    assert resp.status_code == 200
    data = resp.json()
    for d in data:
        assert d["source"] == "seed"

def test_create_and_delete_dimension(client):
    new_dim = {
        "name": "测试自定义维度",
        "category": "技术",
        "requirement_type": "评分项",
        "find_hints": ["测试", "关键词"],
        "locate_in": ["技术规范"],
        "description": "测试用维度"
    }
    resp = client.post("/api/dimensions", json=new_dim)
    assert resp.status_code == 201
    created = resp.json()
    assert created["name"] == "测试自定义维度"
    assert created["source"] == "user"

    # 删除
    dim_id = created["id"]
    resp = client.delete(f"/api/dimensions/{dim_id}")
    assert resp.status_code == 200

def test_cannot_delete_seed_dimension(client):
    resp = client.delete("/api/dimensions/D1")
    assert resp.status_code == 400
    assert "种子" in resp.json()["detail"]

def test_update_dimension(client):
    new_dim = {
        "name": "待更新维度",
        "category": "技术",
        "requirement_type": "信息性",
        "find_hints": ["旧词"],
        "locate_in": ["旧章节"],
    }
    resp = client.post("/api/dimensions", json=new_dim)
    dim_id = resp.json()["id"]

    update = {"name": "更新后的维度", "find_hints": ["新词1", "新词2"]}
    resp = client.put(f"/api/dimensions/{dim_id}", json=update)
    assert resp.status_code == 200
    assert resp.json()["name"] == "更新后的维度"
    assert resp.json()["find_hints"] == ["新词1", "新词2"]
    # 未更新的字段保持不变
    assert resp.json()["category"] == "技术"

    # 清理
    client.delete(f"/api/dimensions/{dim_id}")
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_api_dimensions.py -v
```

Expected: FAIL

- [ ] **Step 3: 编写 backend/api/dimensions.py**

```python
"""维度规则库 CRUD API。"""
from fastapi import APIRouter, Request, HTTPException, Query
from bidagent.schema.dimension_lib import load_dimensions
from bidagent.memory.relational_store import load_approved_dimensions, save_approved_dimension
from bidagent.models import DimensionSpec
from backend.schemas import DimensionCreate, DimensionUpdate, DimensionResponse
from bidagent.config import DB_PATH

router = APIRouter()

SEED_IDS = {f"D{i}" for i in range(1, 12)}  # D1-D11


def _to_response(spec: DimensionSpec, source: str) -> DimensionResponse:
    return DimensionResponse(
        id=spec.id,
        name=spec.name,
        category=spec.category,
        requirement_type=spec.requirement_type,
        find_hints=spec.find_hints,
        locate_in=spec.locate_in,
        description=spec.description,
        source=source,
    )


@router.get("/api/dimensions")
async def list_dimensions(
    request: Request,
    source: str = Query(default=""),
):
    db_path = DB_PATH
    seed = load_dimensions()  # 只返回种子
    approved = load_approved_dimensions(db_path)  # 返回已批准的

    # 合并：种子 + 已批准（已批准的会覆盖种子中同 ID 的）
    seed_ids = {d.id for d in seed}
    result: list[DimensionResponse] = []
    for d in seed:
        if source and source != "seed":
            continue
        # 检查是否被 approved 覆盖
        override = next((a for a in approved if a.id == d.id), None)
        if override:
            result.append(_to_response(override, "user"))
        else:
            result.append(_to_response(d, "seed"))
    for a in approved:
        if a.id not in seed_ids:
            if not source or source == "user":
                result.append(_to_response(a, "user"))

    return result


@router.post("/api/dimensions", status_code=201)
async def create_dimension(body: DimensionCreate):
    db_path = DB_PATH
    # 生成新 ID
    all_dims = load_dimensions(extra=load_approved_dimensions(db_path))
    import re
    nums = [int(m.group(1)) for d in all_dims if (m := re.fullmatch(r"D(\d+)", d.id))]
    new_id = f"D{max(nums) + 1}" if nums else "D1"

    spec = DimensionSpec(
        id=new_id,
        name=body.name,
        category=body.category,
        requirement_type=body.requirement_type,
        find_hints=body.find_hints,
        locate_in=body.locate_in,
        description=body.description,
    )
    save_approved_dimension(spec, db_path, approved_by="web-ui")
    return _to_response(spec, "user")


@router.put("/api/dimensions/{dim_id}")
async def update_dimension(dim_id: str, body: DimensionUpdate):
    db_path = DB_PATH
    if dim_id in SEED_IDS:
        # 种子维度不可编辑 — 创建用户覆盖版本
        raise HTTPException(status_code=400, detail="种子维度不可直接编辑，请新增自定义维度")

    approved = load_approved_dimensions(db_path)
    existing = next((a for a in approved if a.id == dim_id), None)
    if not existing:
        raise HTTPException(status_code=404, detail="维度不存在")

    update_data = body.model_dump(exclude_unset=True)
    updated_dict = existing.model_dump()
    updated_dict.update(update_data)
    updated = DimensionSpec(**updated_dict)
    save_approved_dimension(updated, db_path, approved_by="web-ui")
    return _to_response(updated, "user")


@router.delete("/api/dimensions/{dim_id}")
async def delete_dimension(dim_id: str):
    if dim_id in SEED_IDS:
        raise HTTPException(status_code=400, detail="种子维度不可删除")
    db_path = DB_PATH
    import sqlite3
    conn = sqlite3.connect(db_path)
    conn.execute("DELETE FROM approved_dimensions WHERE id = ?", (dim_id,))
    conn.commit()
    conn.close()
    return {"ok": True}
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_api_dimensions.py -v
```

Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/api/dimensions.py tests/test_api_dimensions.py
git commit -m "feat: add dimension CRUD API endpoints"
```

---

### Task A8: FastAPI 端点 — 任务历史

**Files:**
- Create: `backend/api/tasks.py`
- Create: `tests/test_api_tasks.py`

- [ ] **Step 1: 编写任务历史 API 测试**

```python
# tests/test_api_tasks.py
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
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert data["page"] == 1

def test_list_tasks_pagination(client):
    c, store = client
    for i in range(10):
        store.create_task([f"doc{i}.pdf"])
    resp = c.get("/api/tasks?page=1&limit=3")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["tasks"]) == 3
    assert data["total"] == 10

def test_delete_task(client):
    c, store = client
    t = store.create_task(["to_delete.pdf"])
    resp = c.delete(f"/api/tasks/{t.task_id}")
    assert resp.status_code == 200
    assert store.get_task(t.task_id) is None
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_api_tasks.py -v
```

Expected: FAIL

- [ ] **Step 3: 编写 backend/api/tasks.py**

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/test_api_tasks.py -v
```

Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/api/tasks.py tests/test_api_tasks.py
git commit -m "feat: add task history API endpoints"
```

---

## Part B: React 前端

### Task B1: Vite + React + TypeScript 项目初始化

**Files:**
- Create: `frontend/` (整个 Vite 项目)
- Modify: `backend/main.py` (更新 CORS 确保前端可访问)

- [ ] **Step 1: 使用 Vite 创建 React + TypeScript 项目**

```bash
cd d:\biaoshu_anaylise && npm create vite@latest frontend -- --template react-ts
```

- [ ] **Step 2: 安装依赖**

```bash
cd d:\biaoshu_anaylise\frontend && npm install && npm install react-router-dom @tanstack/react-query tailwindcss @tailwindcss/vite
```

- [ ] **Step 3: 初始化 shadcn/ui**

```bash
cd d:\biaoshu_anaylise\frontend && npx shadcn@latest init -d
```

- [ ] **Step 4: 安装所需 shadcn 组件**

```bash
cd d:\biaoshu_anaylise\frontend && npx shadcn@latest add card button dialog input textarea select progress tabs badge separator scroll-area sheet
```

- [ ] **Step 5: 配置 Tailwind — 编辑 frontend/vite.config.ts**

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
```

- [ ] **Step 6: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/ && git commit -m "feat: scaffold React + Vite + shadcn/ui frontend"
```

---

### Task B2: TypeScript 类型定义 + API 客户端

**Files:**
- Create: `frontend/src/types/index.ts`
- Create: `frontend/src/api/client.ts`

- [ ] **Step 1: 编写 frontend/src/types/index.ts**

```typescript
// ---- 证据 ----
export interface Evidence {
  page: number;
  verbatim_quote: string;
  chunk_id: string;
}

// ---- 维度发现 ----
export interface DimensionFinding {
  dimension_id: string;
  dimension_name: string;
  category: string;
  found: boolean;
  value: string;
  requirement_type: '实质性' | '评分项' | '信息性';
  evidence: Evidence[];
  confidence: number;
  hidden: boolean;
  risk_flag: '废标风险' | '失分风险' | '正常';
}

// ---- 冲突 ----
export interface Conflict {
  dimension_id: string;
  description: string;
  pages: number[];
}

// ---- 报告 ----
export interface Report {
  doc_id: string;
  dimensions: DimensionFinding[];
  missing_dimensions: string[];
  conflicts: Conflict[];
  summary: string;
}

// ---- 维度规格 ----
export interface DimensionSpec {
  id: string;
  name: string;
  category: string;
  requirement_type: '实质性' | '评分项' | '信息性';
  find_hints: string[];
  locate_in: string[];
  description: string;
  source: 'seed' | 'user';
}

// ---- 任务信息 ----
export interface TaskInfo {
  task_id: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  doc_names: string[];
  created_at: string;
  page_count: number;
  dimension_hit: number;
  dimension_total: number;
  report: Report | null;
  error: string | null;
}

// ---- 任务列表 ----
export interface TaskListResponse {
  tasks: TaskInfo[];
  total: number;
  page: number;
  limit: number;
}

// ---- SSE 进度事件 ----
export interface SSEProgressEvent {
  stage: 'parsing' | 'extracting' | 'reducing' | 'auditing' | 'complete';
  message: string;
  percent: number;
  dimension?: string;
}

// ---- 分析创建响应 ----
export interface AnalysisCreateResponse {
  task_id: string;
  status: 'queued';
}

// ---- 反馈 ----
export interface WrongDimensionItem {
  dim_id: string;
  reason: string;
}

export interface MissedDimensionItem {
  name: string;
  category: string;
  requirement_type: '实质性' | '评分项' | '信息性';
  find_hints: string[];
  locate_in: string[];
}

export interface FeedbackRequest {
  wrong: WrongDimensionItem[];
  missed: MissedDimensionItem[];
}

// ---- 候选模式 ----
export interface CandidatePattern {
  index: number;
  dimension_name: string;
  find_hints: string[];
  locate_in: string[];
  reason: string;
}

export interface PatternsResponse {
  patterns: CandidatePattern[];
}

export interface PatternApproveRequest {
  approved: number[];
  rejected: number[];
}

// ---- 维度 CRUD ----
export interface DimensionCreate {
  name: string;
  category: string;
  requirement_type: '实质性' | '评分项' | '信息性';
  find_hints: string[];
  locate_in: string[];
  description?: string;
}

export interface DimensionUpdate {
  name?: string;
  category?: string;
  requirement_type?: '实质性' | '评分项' | '信息性';
  find_hints?: string[];
  locate_in?: string[];
  description?: string;
}
```

- [ ] **Step 2: 编写 frontend/src/api/client.ts**

```typescript
const BASE = '/api';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${url}`, {
    headers: { 'Content-Type': 'application/json', ...options?.headers },
    ...options,
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(err.detail || `HTTP ${resp.status}`);
  }
  return resp.json();
}

// ---- 分析 ----
export async function createAnalysis(files: File[]): Promise<{ task_id: string; status: string }> {
  const form = new FormData();
  files.forEach(f => form.append('files', f));
  const resp = await fetch(`${BASE}/analysis`, { method: 'POST', body: form });
  if (!resp.ok) throw new Error('上传失败');
  return resp.json();
}

export async function getAnalysis(taskId: string): Promise<import('@/types').TaskInfo> {
  return request(`/analysis/${taskId}`);
}

// ---- 反馈 ----
export async function submitFeedback(
  taskId: string,
  body: import('@/types').FeedbackRequest,
): Promise<import('@/types').PatternsResponse> {
  return request(`/analysis/${taskId}/feedback`, {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

export async function getPatterns(taskId: string): Promise<import('@/types').PatternsResponse> {
  return request(`/analysis/${taskId}/patterns`);
}

export async function approvePatterns(
  taskId: string,
  body: import('@/types').PatternApproveRequest,
): Promise<{ ok: boolean }> {
  return request(`/analysis/${taskId}/patterns/approve`, {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

// ---- 任务 ----
export async function listTasks(
  page = 1,
  limit = 20,
  q = '',
): Promise<import('@/types').TaskListResponse> {
  const params = new URLSearchParams({ page: String(page), limit: String(limit) });
  if (q) params.set('q', q);
  return request(`/tasks?${params}`);
}

export async function deleteTask(taskId: string): Promise<{ ok: boolean }> {
  return request(`/tasks/${taskId}`, { method: 'DELETE' });
}

// ---- 维度 ----
export async function listDimensions(source = ''): Promise<import('@/types').DimensionSpec[]> {
  const params = source ? `?source=${source}` : '';
  return request(`/dimensions${params}`);
}

export async function createDimension(
  body: import('@/types').DimensionCreate,
): Promise<import('@/types').DimensionSpec> {
  return request('/dimensions', { method: 'POST', body: JSON.stringify(body) });
}

export async function updateDimension(
  id: string,
  body: import('@/types').DimensionUpdate,
): Promise<import('@/types').DimensionSpec> {
  return request(`/dimensions/${id}`, { method: 'PUT', body: JSON.stringify(body) });
}

export async function deleteDimension(id: string): Promise<{ ok: boolean }> {
  return request(`/dimensions/${id}`, { method: 'DELETE' });
}
```

- [ ] **Step 3: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/src/types/ frontend/src/api/ && git commit -m "feat: add TypeScript types + API client"
```

---

### Task B3: 自定义 Hooks

**Files:**
- Create: `frontend/src/hooks/useSSE.ts`
- Create: `frontend/src/hooks/useAnalysis.ts`
- Create: `frontend/src/hooks/useDimensions.ts`
- Create: `frontend/src/hooks/useTasks.ts`
- Create: `frontend/src/hooks/useUpload.ts`

- [ ] **Step 1: 编写 frontend/src/hooks/useSSE.ts**

```typescript
import { useState, useEffect, useRef, useCallback } from 'react';
import type { SSEProgressEvent } from '@/types';

interface SSEState {
  stage: string;
  message: string;
  percent: number;
  dimension?: string;
  isComplete: boolean;
  error: string | null;
}

export function useSSE(taskId: string | null) {
  const [state, setState] = useState<SSEState>({
    stage: '',
    message: '准备中...',
    percent: 0,
    isComplete: false,
    error: null,
  });
  const eventSourceRef = useRef<EventSource | null>(null);

  const connect = useCallback(() => {
    if (!taskId) return;

    const es = new EventSource(`/api/analysis/${taskId}/sse`);
    eventSourceRef.current = es;

    es.addEventListener('progress', (e) => {
      const data: SSEProgressEvent = JSON.parse(e.data);
      setState({
        stage: data.stage,
        message: data.message,
        percent: data.percent,
        dimension: data.dimension,
        isComplete: false,
        error: null,
      });
    });

    es.addEventListener('complete', () => {
      setState(s => ({ ...s, isComplete: true, stage: 'complete', message: '分析完成', percent: 100 }));
      es.close();
    });

    es.addEventListener('error', (e) => {
      let msg = '连接中断';
      try {
        const data = JSON.parse((e as MessageEvent).data);
        msg = data.message || msg;
      } catch {}
      setState(s => ({ ...s, error: msg }));
      es.close();
    });

    es.onerror = () => {
      // EventSource 会自动重连，但如果已经 complete/error 就不管
    };
  }, [taskId]);

  useEffect(() => {
    connect();
    return () => {
      eventSourceRef.current?.close();
    };
  }, [connect]);

  return state;
}
```

- [ ] **Step 2: 编写 frontend/src/hooks/useUpload.ts**

```typescript
import { useMutation } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { createAnalysis } from '@/api/client';

export function useUpload() {
  const navigate = useNavigate();

  return useMutation({
    mutationFn: (files: File[]) => createAnalysis(files),
    onSuccess: (data) => {
      navigate(`/analysis/${data.task_id}`);
    },
  });
}
```

- [ ] **Step 3: 编写 frontend/src/hooks/useAnalysis.ts**

```typescript
import { useQuery } from '@tanstack/react-query';
import { getAnalysis } from '@/api/client';

export function useAnalysis(taskId: string | undefined) {
  return useQuery({
    queryKey: ['analysis', taskId],
    queryFn: () => getAnalysis(taskId!),
    enabled: !!taskId,
  });
}
```

- [ ] **Step 4: 编写 frontend/src/hooks/useDimensions.ts**

```typescript
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { listDimensions, createDimension, updateDimension, deleteDimension } from '@/api/client';
import type { DimensionCreate, DimensionUpdate } from '@/types';

export function useDimensions(source = '') {
  return useQuery({
    queryKey: ['dimensions', source],
    queryFn: () => listDimensions(source),
  });
}

export function useCreateDimension() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: DimensionCreate) => createDimension(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dimensions'] }),
  });
}

export function useUpdateDimension() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: DimensionUpdate }) => updateDimension(id, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dimensions'] }),
  });
}

export function useDeleteDimension() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deleteDimension(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dimensions'] }),
  });
}
```

- [ ] **Step 5: 编写 frontend/src/hooks/useTasks.ts**

```typescript
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { listTasks, deleteTask } from '@/api/client';

export function useTasks(page = 1, limit = 20, q = '') {
  return useQuery({
    queryKey: ['tasks', page, limit, q],
    queryFn: () => listTasks(page, limit, q),
  });
}

export function useDeleteTask() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (taskId: string) => deleteTask(taskId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['tasks'] }),
  });
}
```

- [ ] **Step 6: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/src/hooks/ && git commit -m "feat: add custom hooks (SSE, upload, analysis, dimensions, tasks)"
```

---

### Task B4: App Shell + 路由

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/main.tsx`
- Create: `frontend/src/components/layout/AppShell.tsx`

- [ ] **Step 1: 编写 frontend/src/main.tsx**

```typescript
import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from './App';
import './index.css';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 30_000 },
  },
});

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
```

- [ ] **Step 2: 编写 frontend/src/components/layout/AppShell.tsx**

```typescript
import { Link, useLocation, Outlet } from 'react-router-dom';
import { cn } from '@/lib/utils';

const NAV_ITEMS = [
  { to: '/', label: '📊 仪表盘', icon: '📊' },
];

export default function AppShell() {
  const location = useLocation();
  const isDetailPage = location.pathname.startsWith('/analysis/');

  return (
    <div className="min-h-screen bg-gray-50">
      {/* 顶部导航 */}
      <header className="bg-white border-b border-gray-200 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <Link to="/" className="font-bold text-lg text-gray-900 hover:text-blue-600 transition-colors">
              标书分析工作台
            </Link>
            <nav className="hidden sm:flex gap-1">
              {NAV_ITEMS.map(item => (
                <Link
                  key={item.to}
                  to={item.to}
                  className={cn(
                    'px-3 py-1.5 rounded-md text-sm font-medium transition-colors',
                    location.pathname === item.to
                      ? 'bg-blue-50 text-blue-700'
                      : 'text-gray-600 hover:text-gray-900 hover:bg-gray-100'
                  )}
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
          {isDetailPage && (
            <Link to="/" className="text-sm text-gray-500 hover:text-gray-700">
              ← 返回仪表盘
            </Link>
          )}
        </div>
      </header>

      {/* 主内容区 */}
      <main className="max-w-7xl mx-auto px-4 py-6">
        <Outlet />
      </main>
    </div>
  );
}
```

- [ ] **Step 3: 编写 frontend/src/App.tsx**

```typescript
import { Routes, Route } from 'react-router-dom';
import AppShell from '@/components/layout/AppShell';
import Dashboard from '@/pages/Dashboard';
import AnalysisDetail from '@/pages/AnalysisDetail';

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/analysis/:taskId" element={<AnalysisDetail />} />
      </Route>
    </Routes>
  );
}
```

- [ ] **Step 4: 创建占位页面 frontend/src/pages/Dashboard.tsx**

```typescript
export default function Dashboard() {
  return <div>Dashboard</div>;
}
```

- [ ] **Step 5: 创建占位页面 frontend/src/pages/AnalysisDetail.tsx**

```typescript
import { useParams } from 'react-router-dom';

export default function AnalysisDetail() {
  const { taskId } = useParams<{ taskId: string }>();
  return <div>Analysis Detail: {taskId}</div>;
}
```

- [ ] **Step 6: 创建 frontend/src/lib/utils.ts** (shadcn 需要)

```typescript
import { type ClassValue, clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
```

- [ ] **Step 7: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/src/ && git commit -m "feat: add AppShell + routing + placeholder pages"
```

---

### Task B5: Dashboard 页面 — 任务列表 + 上传弹窗

**Files:**
- Create: `frontend/src/components/dashboard/TaskCard.tsx`
- Create: `frontend/src/components/dashboard/TaskList.tsx`
- Create: `frontend/src/components/dashboard/UploadDialog.tsx`
- Modify: `frontend/src/pages/Dashboard.tsx`

- [ ] **Step 1: 编写 TaskCard.tsx**

```typescript
import { useNavigate } from 'react-router-dom';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { TaskInfo } from '@/types';

const STATUS_MAP: Record<string, { label: string; variant: 'default' | 'secondary' | 'destructive' | 'outline' }> = {
  queued: { label: '排队中', variant: 'secondary' },
  running: { label: '分析中', variant: 'default' },
  completed: { label: '已完成', variant: 'outline' },
  failed: { label: '失败', variant: 'destructive' },
};

export default function TaskCard({ task, onDelete }: { task: TaskInfo; onDelete?: (id: string) => void }) {
  const navigate = useNavigate();
  const st = STATUS_MAP[task.status] || STATUS_MAP.queued;

  return (
    <Card
      className="cursor-pointer hover:shadow-md transition-shadow"
      onClick={() => navigate(`/analysis/${task.task_id}`)}
    >
      <CardContent className="p-4">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <h3 className="font-semibold text-sm truncate">
                {task.doc_names.join(', ')}
              </h3>
              <Badge variant={st.variant}>{st.label}</Badge>
            </div>
            <div className="flex gap-4 text-xs text-gray-500">
              <span>📅 {new Date(task.created_at).toLocaleString('zh-CN')}</span>
              {task.page_count > 0 && <span>📄 {task.page_count} 页</span>}
              {task.status === 'completed' && (
                <span className="text-green-600">
                  ✅ {task.dimension_hit}/{task.dimension_total} 维度命中
                </span>
              )}
            </div>
            {task.error && <p className="text-xs text-red-500 mt-1 truncate">{task.error}</p>}
          </div>
          {onDelete && (
            <Button
              variant="ghost"
              size="sm"
              className="text-gray-400 hover:text-red-600 flex-shrink-0"
              onClick={(e) => { e.stopPropagation(); onDelete(task.task_id); }}
            >
              🗑
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
```

- [ ] **Step 2: 编写 TaskList.tsx**

```typescript
import { useState } from 'react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { useTasks, useDeleteTask } from '@/hooks/useTasks';
import TaskCard from './TaskCard';

export default function TaskList() {
  const [page, setPage] = useState(1);
  const [q, setQ] = useState('');
  const [search, setSearch] = useState('');
  const { data, isLoading } = useTasks(page, 20, search);
  const deleteTask = useDeleteTask();

  const handleSearch = () => setSearch(q);

  return (
    <div>
      <div className="flex items-center gap-2 mb-4">
        <Input
          placeholder="搜索标书名称..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
          className="max-w-xs"
        />
        <Button variant="outline" size="sm" onClick={handleSearch}>搜索</Button>
      </div>

      {isLoading && <p className="text-sm text-gray-500">加载中...</p>}

      {data?.tasks.length === 0 && !isLoading && (
        <p className="text-sm text-gray-400 py-8 text-center">暂无分析记录，点击「新建分析」开始</p>
      )}

      <div className="space-y-3">
        {data?.tasks.map(task => (
          <TaskCard key={task.task_id} task={task} onDelete={(id) => deleteTask.mutate(id)} />
        ))}
      </div>

      {data && data.total > data.limit && (
        <div className="flex items-center justify-center gap-2 mt-4">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>
            上一页
          </Button>
          <span className="text-sm text-gray-500">
            {page} / {Math.ceil(data.total / data.limit)}
          </span>
          <Button variant="outline" size="sm"
            disabled={page >= Math.ceil(data.total / data.limit)}
            onClick={() => setPage(p => p + 1)}>
            下一页
          </Button>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: 编写 UploadDialog.tsx**

```typescript
import { useState, useRef } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { useUpload } from '@/hooks/useUpload';

export default function UploadDialog() {
  const [open, setOpen] = useState(false);
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const upload = useUpload();

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const dropped = Array.from(e.dataTransfer.files);
    setFiles(prev => [...prev, ...dropped]);
  };

  const handleSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setFiles(prev => [...prev, ...Array.from(e.target.files!)]);
    }
  };

  const handleSubmit = () => {
    if (files.length === 0) return;
    upload.mutate(files);
    setOpen(false);
    setFiles([]);
  };

  const removeFile = (i: number) => {
    setFiles(prev => prev.filter((_, idx) => idx !== i));
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button className="bg-blue-600 hover:bg-blue-700">+ 新建分析</Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>上传标书文件</DialogTitle>
        </DialogHeader>

        <div
          className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
            dragging ? 'border-blue-400 bg-blue-50' : 'border-gray-300'
          }`}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
        >
          <p className="text-sm text-gray-500 mb-2">拖拽文件到此处，或点击选择</p>
          <p className="text-xs text-gray-400">支持 PDF / DOC / DOCX / XLS / XLSX</p>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".pdf,.doc,.docx,.xls,.xlsx"
            className="hidden"
            onChange={handleSelect}
          />
        </div>

        {files.length > 0 && (
          <div className="space-y-1 max-h-32 overflow-auto">
            {files.map((f, i) => (
              <div key={i} className="flex items-center justify-between text-sm bg-gray-50 rounded px-3 py-1.5">
                <span className="truncate">{f.name}</span>
                <button onClick={() => removeFile(i)} className="text-red-400 hover:text-red-600 ml-2">×</button>
              </div>
            ))}
          </div>
        )}

        <div className="flex justify-end gap-2 mt-2">
          <Button variant="outline" onClick={() => { setOpen(false); setFiles([]); }}>取消</Button>
          <Button onClick={handleSubmit} disabled={files.length === 0 || upload.isPending}>
            {upload.isPending ? '提交中...' : `开始分析 (${files.length} 个文件)`}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
```

- [ ] **Step 4: 更新 Dashboard.tsx**

```typescript
import TaskList from '@/components/dashboard/TaskList';
import UploadDialog from '@/components/dashboard/UploadDialog';
import DimensionLibrary from '@/components/dimensions/DimensionLibrary';

export default function Dashboard() {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      {/* 左侧：分析历史 */}
      <div className="lg:col-span-2">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-800">📋 分析历史</h2>
          <UploadDialog />
        </div>
        <TaskList />
      </div>

      {/* 右侧：维度规则库 */}
      <div>
        <DimensionLibrary />
      </div>
    </div>
  );
}
```

- [ ] **Step 5: 创建占位 DimensionLibrary**

```bash
mkdir -p frontend/src/components/dimensions
```

```typescript
// frontend/src/components/dimensions/DimensionLibrary.tsx
export default function DimensionLibrary() {
  return <div className="bg-white rounded-lg border p-4">
    <h2 className="text-lg font-semibold mb-4">🗂️ 维度规则库</h2>
    <p className="text-sm text-gray-400">加载中...</p>
  </div>;
}
```

- [ ] **Step 6: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/src/ && git commit -m "feat: add Dashboard page with TaskList + UploadDialog"
```

---

### Task B6: 维度规则库组件

**Files:**
- Create: `frontend/src/components/dimensions/DimensionCard.tsx`
- Modify: `frontend/src/components/dimensions/DimensionLibrary.tsx`
- Create: `frontend/src/components/dimensions/DimensionDialog.tsx`

- [ ] **Step 1: 编写 DimensionCard.tsx**

```typescript
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { DimensionSpec } from '@/types';

const TYPE_COLORS: Record<string, string> = {
  '实质性': 'bg-red-100 text-red-700',
  '评分项': 'bg-yellow-100 text-yellow-700',
  '信息性': 'bg-blue-100 text-blue-700',
};

export default function DimensionCard({
  dim,
  onEdit,
  onDelete,
}: {
  dim: DimensionSpec;
  onEdit?: (dim: DimensionSpec) => void;
  onDelete?: (id: string) => void;
}) {
  return (
    <div className={`border rounded-lg p-3 ${dim.source === 'user' ? 'border-blue-300 bg-blue-50/30' : 'border-gray-200'}`}>
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-mono text-gray-400">{dim.id}</span>
          <span className="font-semibold text-sm">{dim.name}</span>
        </div>
        <Badge variant="outline" className={TYPE_COLORS[dim.requirement_type] || ''}>
          {dim.requirement_type}
        </Badge>
      </div>
      <p className="text-xs text-gray-500 mt-1">
        关键词: {dim.find_hints.slice(0, 4).join(', ')}{dim.find_hints.length > 4 ? '...' : ''}
      </p>
      {dim.locate_in.length > 0 && (
        <p className="text-xs text-gray-400 mt-0.5">定位: {dim.locate_in.join(', ')}</p>
      )}
      <div className="flex items-center gap-2 mt-2">
        <Badge variant="secondary" className="text-[10px]">{dim.source === 'seed' ? '种子' : '用户新增'}</Badge>
        {dim.source === 'user' && (
          <div className="flex gap-1 ml-auto">
            {onEdit && <Button variant="ghost" size="sm" className="h-6 text-xs px-2" onClick={() => onEdit(dim)}>✏️</Button>}
            {onDelete && <Button variant="ghost" size="sm" className="h-6 text-xs px-2 text-red-500" onClick={() => onDelete(dim.id)}>🗑</Button>}
          </div>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: 编写 DimensionDialog.tsx**

```typescript
import { useState, useEffect } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import type { DimensionSpec, DimensionCreate } from '@/types';

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSave: (data: DimensionCreate) => void;
  editDim?: DimensionSpec | null;
  isPending?: boolean;
}

export default function DimensionDialog({ open, onOpenChange, onSave, editDim, isPending }: Props) {
  const [name, setName] = useState('');
  const [category, setCategory] = useState('商务');
  const [reqType, setReqType] = useState<'实质性' | '评分项' | '信息性'>('信息性');
  const [hints, setHints] = useState('');
  const [locateIn, setLocateIn] = useState('');
  const [description, setDescription] = useState('');

  useEffect(() => {
    if (editDim) {
      setName(editDim.name);
      setCategory(editDim.category);
      setReqType(editDim.requirement_type);
      setHints(editDim.find_hints.join(', '));
      setLocateIn(editDim.locate_in.join(', '));
      setDescription(editDim.description || '');
    } else {
      setName(''); setCategory('商务'); setReqType('信息性');
      setHints(''); setLocateIn(''); setDescription('');
    }
  }, [editDim, open]);

  const handleSubmit = () => {
    if (!name.trim() || !hints.trim()) return;
    onSave({
      name: name.trim(),
      category,
      requirement_type: reqType,
      find_hints: hints.split(',').map(s => s.trim()).filter(Boolean),
      locate_in: locateIn.split(',').map(s => s.trim()).filter(Boolean),
      description,
    });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{editDim ? `编辑维度 ${editDim.id}` : '新增维度规则'}</DialogTitle>
        </DialogHeader>

        <div className="space-y-3">
          <div>
            <Label>维度名称 *</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="例如：绿色施工要求" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>类别 *</Label>
              <Select value={category} onValueChange={setCategory}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {['资格', '商务', '技术', '法律', '价格'].map(c => (
                    <SelectItem key={c} value={c}>{c}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label>要求类型 *</Label>
              <Select value={reqType} onValueChange={(v) => setReqType(v as typeof reqType)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="实质性">实质性（废标风险）</SelectItem>
                  <SelectItem value="评分项">评分项</SelectItem>
                  <SelectItem value="信息性">信息性</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <div>
            <Label>触发关键词 *（逗号分隔）</Label>
            <Input value={hints} onChange={(e) => setHints(e.target.value)} placeholder="环保, 绿色建筑, 节能减排" />
          </div>
          <div>
            <Label>文档中位置提示（逗号分隔）</Label>
            <Input value={locateIn} onChange={(e) => setLocateIn(e.target.value)} placeholder="技术规范, 合同条款" />
          </div>
          <div>
            <Label>详细说明</Label>
            <Textarea value={description} onChange={(e) => setDescription(e.target.value)} placeholder="描述该维度的具体要求..." rows={2} />
          </div>
        </div>

        <div className="flex justify-end gap-2 mt-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>取消</Button>
          <Button onClick={handleSubmit} disabled={isPending || !name.trim() || !hints.trim()}>
            {editDim ? '保存修改' : '保存维度'}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
```

- [ ] **Step 3: 更新 DimensionLibrary.tsx**

```typescript
import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { useDimensions, useCreateDimension, useDeleteDimension, useUpdateDimension } from '@/hooks/useDimensions';
import DimensionCard from './DimensionCard';
import DimensionDialog from './DimensionDialog';
import type { DimensionSpec, DimensionCreate } from '@/types';

export default function DimensionLibrary() {
  const { data: dims, isLoading } = useDimensions();
  const createDim = useCreateDimension();
  const deleteDim = useDeleteDimension();
  const updateDim = useUpdateDimension();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editDim, setEditDim] = useState<DimensionSpec | null>(null);

  const handleSave = (data: DimensionCreate) => {
    if (editDim) {
      updateDim.mutate({ id: editDim.id, body: data }, {
        onSuccess: () => { setDialogOpen(false); setEditDim(null); }
      });
    } else {
      createDim.mutate(data, {
        onSuccess: () => { setDialogOpen(false); }
      });
    }
  };

  return (
    <div className="bg-white rounded-lg border p-4">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold">🗂️ 维度规则库</h2>
        <Button
          size="sm"
          variant="outline"
          className="border-blue-300 text-blue-600 hover:bg-blue-50"
          onClick={() => { setEditDim(null); setDialogOpen(true); }}
        >
          + 新增维度
        </Button>
      </div>

      {isLoading && <p className="text-sm text-gray-400">加载中...</p>}

      <div className="space-y-2 max-h-[600px] overflow-y-auto">
        {dims?.map(dim => (
          <DimensionCard
            key={dim.id}
            dim={dim}
            onEdit={dim.source === 'user' ? (d) => { setEditDim(d); setDialogOpen(true); } : undefined}
            onDelete={dim.source === 'user' ? (id) => { if (confirm('确定删除该维度?')) deleteDim.mutate(id); } : undefined}
          />
        ))}
      </div>

      <DimensionDialog
        open={dialogOpen}
        onOpenChange={(open) => { setDialogOpen(open); if (!open) setEditDim(null); }}
        onSave={handleSave}
        editDim={editDim}
        isPending={createDim.isPending || updateDim.isPending}
      />
    </div>
  );
}
```

- [ ] **Step 4: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/src/components/dimensions/ && git commit -m "feat: add DimensionLibrary with CRUD"
```

---

### Task B7: AnalysisDetail 页面 — 进度面板 + 报告摘要

**Files:**
- Create: `frontend/src/components/analysis/ProgressPanel.tsx`
- Create: `frontend/src/components/analysis/ReportSummary.tsx`
- Modify: `frontend/src/pages/AnalysisDetail.tsx`

- [ ] **Step 1: 编写 ProgressPanel.tsx**

```typescript
import { Progress } from '@/components/ui/progress';
import type { SSEProgressEvent } from '@/types';

const STAGE_LABELS: Record<string, string> = {
  parsing: '📄 解析文档',
  extracting: '🔍 提取维度',
  reducing: '🔗 合并结果',
  auditing: '✅ 审计证据',
  complete: '🎉 分析完成',
};

export default function ProgressPanel({ stage, message, percent, error }: {
  stage: string;
  message: string;
  percent: number;
  error: string | null;
}) {
  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
        <p className="text-red-600 font-medium">分析失败</p>
        <p className="text-sm text-red-500 mt-1">{error}</p>
      </div>
    );
  }

  return (
    <div className="bg-white border rounded-lg p-6">
      <div className="flex items-center gap-3 mb-4">
        <span className="text-2xl">{stage === 'complete' ? '🎉' : '⏳'}</span>
        <div>
          <p className="font-semibold text-gray-800">
            {STAGE_LABELS[stage] || '处理中...'}
          </p>
          <p className="text-sm text-gray-500">{message}</p>
        </div>
      </div>
      <Progress value={percent} className="h-2" />
      <p className="text-xs text-gray-400 mt-2 text-right">{Math.round(percent)}%</p>
    </div>
  );
}
```

- [ ] **Step 2: 编写 ReportSummary.tsx**

```typescript
interface Props {
  hit: number;
  wrong: number;
  missed: number;
  conflicts: number;
}

export default function ReportSummary({ hit, wrong, missed, conflicts }: Props) {
  const items = [
    { label: '✅ 已命中', value: hit, color: 'bg-green-50 text-green-700 border-green-200' },
    { label: '❌ 已标记错误', value: wrong, color: 'bg-red-50 text-red-700 border-red-200' },
    { label: '⚠️ 遗漏待补充', value: missed, color: 'bg-yellow-50 text-yellow-700 border-yellow-200' },
    { label: '⚡ 冲突', value: conflicts, color: 'bg-gray-50 text-gray-700 border-gray-200' },
  ];

  return (
    <div className="grid grid-cols-4 gap-3 mb-6">
      {items.map(item => (
        <div key={item.label} className={`border rounded-lg p-3 text-center ${item.color}`}>
          <div className="text-2xl font-bold">{item.value}</div>
          <div className="text-xs mt-0.5">{item.label}</div>
        </div>
      ))}
    </div>
  );
}
```

- [ ] **Step 3: 更新 AnalysisDetail.tsx（带状态管理框架）**

```typescript
import { useParams } from 'react-router-dom';
import { useSSE } from '@/hooks/useSSE';
import { useAnalysis } from '@/hooks/useAnalysis';
import ProgressPanel from '@/components/analysis/ProgressPanel';
import ReportSummary from '@/components/analysis/ReportSummary';

export default function AnalysisDetail() {
  const { taskId } = useParams<{ taskId: string }>();
  const sse = useSSE(taskId ?? null);
  const { data: task, refetch } = useAnalysis(taskId);

  // SSE 完成时刷新报告数据
  if (sse.isComplete && task?.status !== 'completed') {
    refetch();
  }

  const isLoading = task?.status === 'queued' || task?.status === 'running' || (!task?.report && !sse.isComplete);

  if (isLoading && taskId) {
    return (
      <div className="max-w-2xl mx-auto mt-12">
        <ProgressPanel
          stage={sse.stage}
          message={sse.message}
          percent={sse.percent}
          error={sse.error}
        />
      </div>
    );
  }

  if (task?.status === 'failed') {
    return (
      <div className="max-w-2xl mx-auto mt-12">
        <ProgressPanel stage="" message="" percent={0} error={task.error || '分析失败'} />
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-xl font-bold mb-1">{task?.doc_names?.join(', ')}</h1>
      <p className="text-sm text-gray-500 mb-6">
        📅 {task?.created_at ? new Date(task.created_at).toLocaleString('zh-CN') : ''}
      </p>

      <ReportSummary
        hit={task?.dimension_hit ?? 0}
        wrong={0}
        missed={task?.report?.missing_dimensions?.length ?? 0}
        conflicts={task?.report?.conflicts?.length ?? 0}
      />

      {/* TODO: Task B8-B10 维度卡片列表 */}
      <div className="space-y-4">
        <p className="text-sm text-gray-400 text-center py-8">维度详情组件将在后续任务中实现</p>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/src/ && git commit -m "feat: add AnalysisDetail page with ProgressPanel + ReportSummary"
```

---

### Task B8: 已命中维度卡片列表

**Files:**
- Create: `frontend/src/components/analysis/HitDimensionCard.tsx`
- Create: `frontend/src/components/analysis/EvidencePanel.tsx`
- Modify: `frontend/src/pages/AnalysisDetail.tsx`

- [ ] **Step 1: 编写 EvidencePanel.tsx**

```typescript
import { useState } from 'react';
import { Button } from '@/components/ui/button';
import type { Evidence } from '@/types';

export default function EvidencePanel({ evidence }: { evidence: Evidence[] }) {
  const [show, setShow] = useState(false);
  if (!evidence || evidence.length === 0) return null;

  return (
    <div>
      <Button variant="link" size="sm" className="text-xs text-blue-600 p-0 h-auto" onClick={() => setShow(!show)}>
        📎 查看证据 ({evidence.length} 条)
      </Button>
      {show && (
        <div className="mt-2 space-y-2">
          {evidence.map((e, i) => (
            <div key={i} className="bg-gray-50 rounded p-2 text-xs">
              <p className="text-gray-700 italic">"{e.verbatim_quote}"</p>
              <p className="text-gray-400 mt-1">📄 p.{e.page}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: 编写 HitDimensionCard.tsx**

```typescript
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import EvidencePanel from './EvidencePanel';
import type { DimensionFinding } from '@/types';

const RISK_COLORS: Record<string, string> = {
  '废标风险': 'bg-red-100 text-red-700',
  '失分风险': 'bg-yellow-100 text-yellow-700',
  '正常': 'bg-green-100 text-green-700',
};

export default function HitDimensionCard({
  dim,
  onMarkWrong,
}: {
  dim: DimensionFinding;
  onMarkWrong?: (dim: DimensionFinding) => void;
}) {
  return (
    <Card className="border-green-200 bg-green-50/30">
      <CardContent className="p-4">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <span className="font-semibold text-sm">{dim.dimension_id} {dim.dimension_name}</span>
              <Badge variant="outline" className="text-[10px]">{dim.requirement_type}</Badge>
              {dim.risk_flag !== '正常' && (
                <Badge className={RISK_COLORS[dim.risk_flag] || ''}>{dim.risk_flag}</Badge>
              )}
              <span className="text-[10px] text-gray-400">
                置信度 {(dim.confidence * 100).toFixed(0)}%
              </span>
            </div>
            <p className="text-sm text-gray-800 font-medium mt-1">{dim.value || '(无具体值)'}</p>
            {dim.evidence && dim.evidence.length > 0 && (
              <p className="text-xs text-gray-500 mt-0.5">
                📄 p.{dim.evidence[0].page}{dim.evidence.length > 1 ? ` 等 ${dim.evidence.length} 处` : ''}
              </p>
            )}
            <EvidencePanel evidence={dim.evidence || []} />
          </div>
          {onMarkWrong && (
            <Button
              variant="outline"
              size="sm"
              className="text-xs border-red-300 text-red-600 hover:bg-red-50 flex-shrink-0 ml-3"
              onClick={() => onMarkWrong(dim)}
            >
              ❌ 标记为错误
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
```

- [ ] **Step 3: 更新 AnalysisDetail.tsx 加入已命中维度列表**

在 `AnalysisDetail.tsx` 的 return 中替换 TODO 占位：

```typescript
import { useState } from 'react';
// ... other imports ...
import HitDimensionCard from '@/components/analysis/HitDimensionCard';
import type { DimensionFinding } from '@/types';

// 在组件内部添加状态：
const [wrongDims, setWrongDims] = useState<{ dim: DimensionFinding; reason: string }[]>([]);
const [missedDims, setMissedDims] = useState<{
  name: string; category: string; requirement_type: '实质性' | '评分项' | '信息性';
  find_hints: string[]; locate_in: string[];
}[]>([]);

const handleMarkWrong = (dim: DimensionFinding) => {
  setWrongDims(prev => [...prev, { dim, reason: '' }]);
};
const handleUndoWrong = (index: number) => {
  setWrongDims(prev => prev.filter((_, i) => i !== index));
};

// 在 ReportSummary 之后替换：
{/* ✅ 已命中维度 */}
<div>
  <h3 className="font-semibold text-sm text-gray-700 mb-3">
    ✅ 已命中维度
    <span className="text-gray-400 font-normal ml-1">
      （共 {task?.report?.dimensions?.filter(d => d.found).length || 0} 项，可逐条标记错误）
    </span>
  </h3>
  <div className="space-y-3">
    {task?.report?.dimensions?.filter(d => d.found).map(dim => (
      <HitDimensionCard
        key={dim.dimension_id}
        dim={dim}
        onMarkWrong={wrongDims.some(w => w.dim.dimension_id === dim.dimension_id) ? undefined : handleMarkWrong}
      />
    ))}
    {(!task?.report?.dimensions || task.report.dimensions.filter(d => d.found).length === 0) && (
      <p className="text-sm text-gray-400 py-4 text-center">暂无已命中维度</p>
    )}
  </div>
</div>
```

- [ ] **Step 4: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/src/ && git commit -m "feat: add HitDimensionCard with evidence panel"
```

---

### Task B9: 错误标注 + 遗漏补充组件

**Files:**
- Create: `frontend/src/components/feedback/WrongDimensionCard.tsx`
- Create: `frontend/src/components/feedback/MissedDimensionForm.tsx`
- Modify: `frontend/src/pages/AnalysisDetail.tsx`

- [ ] **Step 1: 编写 WrongDimensionCard.tsx**

```typescript
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import type { DimensionFinding } from '@/types';

interface Props {
  dim: DimensionFinding;
  reason: string;
  onReasonChange: (reason: string) => void;
  onUndo: () => void;
}

export default function WrongDimensionCard({ dim, reason, onReasonChange, onUndo }: Props) {
  return (
    <Card className="border-red-300 bg-red-50/50">
      <CardContent className="p-4">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="font-semibold text-sm">{dim.dimension_id} {dim.dimension_name}</span>
              <span className="text-xs bg-red-100 text-red-700 px-1.5 py-0.5 rounded">❌ 已标记错误</span>
            </div>
            <p className="text-sm text-red-700 line-through mt-1">{dim.value || '(无具体值)'}</p>
            {dim.evidence && dim.evidence.length > 0 && (
              <p className="text-xs text-gray-500 mt-0.5">📎 原证据：p.{dim.evidence[0].page}</p>
            )}
            <div className="mt-3">
              <p className="text-xs text-gray-500 mb-1">错误原因：</p>
              <Input
                className="text-sm h-8"
                placeholder="说明哪里错了..."
                value={reason}
                onChange={(e) => onReasonChange(e.target.value)}
              />
            </div>
          </div>
          <Button variant="ghost" size="sm" className="text-xs flex-shrink-0 ml-3" onClick={onUndo}>
            ↩️ 撤销
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
```

- [ ] **Step 2: 编写 MissedDimensionForm.tsx**

```typescript
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

interface MissedDimData {
  name: string;
  category: string;
  requirement_type: '实质性' | '评分项' | '信息性';
  find_hints: string[];
  locate_in: string[];
}

interface Props {
  data: MissedDimData;
  onChange: (data: MissedDimData) => void;
  onRemove: () => void;
  index: number;
}

export default function MissedDimensionForm({ data, onChange, onRemove, index }: Props) {
  return (
    <div className="border-2 border-dashed border-yellow-300 rounded-lg p-4 bg-yellow-50/30">
      <div className="flex items-start gap-3">
        <span className="text-lg mt-1">⚠️</span>
        <div className="flex-1 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-yellow-800">遗漏维度 #{index + 1}</span>
            <Button variant="ghost" size="sm" className="text-xs text-red-500 h-7" onClick={onRemove}>✕ 移除</Button>
          </div>
          <div>
            <label className="text-xs text-gray-500 mb-1 block">维度名称 *</label>
            <Input
              className="h-8 text-sm"
              placeholder="例如：联合体投标要求"
              value={data.name}
              onChange={(e) => onChange({ ...data, name: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-gray-500 mb-1 block">类别</label>
              <Select value={data.category} onValueChange={(v) => onChange({ ...data, category: v })}>
                <SelectTrigger className="h-8 text-sm"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {['资格', '商务', '技术', '法律', '价格'].map(c => (
                    <SelectItem key={c} value={c}>{c}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <label className="text-xs text-gray-500 mb-1 block">要求类型</label>
              <Select value={data.requirement_type} onValueChange={(v) => onChange({ ...data, requirement_type: v as any })}>
                <SelectTrigger className="h-8 text-sm"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="实质性">实质性</SelectItem>
                  <SelectItem value="评分项">评分项</SelectItem>
                  <SelectItem value="信息性">信息性</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <div>
            <label className="text-xs text-gray-500 mb-1 block">触发关键词（逗号分隔）</label>
            <Input
              className="h-8 text-sm"
              placeholder="联合体, 牵头方, 成员单位"
              value={data.find_hints.join(', ')}
              onChange={(e) => onChange({ ...data, find_hints: e.target.value.split(',').map(s => s.trim()).filter(Boolean) })}
            />
          </div>
          <div>
            <label className="text-xs text-gray-500 mb-1 block">在文档中的位置/页码（可选）</label>
            <Input
              className="h-8 text-sm"
              placeholder="p.30-32 · 投标人须知 §2.5"
              value={data.locate_in.join(', ')}
              onChange={(e) => onChange({ ...data, locate_in: e.target.value.split(',').map(s => s.trim()).filter(Boolean) })}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: 更新 AnalysisDetail.tsx 加入错误列表 + 遗漏列表 + 反馈提交**

在 AnalysisDetail.tsx 的已命中维度列表之后添加：

```typescript
import WrongDimensionCard from '@/components/feedback/WrongDimensionCard';
import MissedDimensionForm from '@/components/feedback/MissedDimensionForm';
import { Button } from '@/components/ui/button';
import { submitFeedback, getPatterns, approvePatterns } from '@/api/client';
import type { MissedDimensionItem, CandidatePattern } from '@/types';

// ... 在组件中添加更多状态和方法 ...

const [feedbackSubmitted, setFeedbackSubmitted] = useState(false);
const [patterns, setPatterns] = useState<CandidatePattern[]>([]);
const [submitting, setSubmitting] = useState(false);

const addMissedDim = () => {
  setMissedDims(prev => [...prev, {
    name: '', category: '商务', requirement_type: '信息性',
    find_hints: [], locate_in: [],
  }]);
};

const handleSubmitFeedback = async () => {
  if (!taskId) return;
  setSubmitting(true);
  try {
    const result = await submitFeedback(taskId, {
      wrong: wrongDims.map(w => ({ dim_id: w.dim.dimension_id, reason: w.reason })),
      missed: missedDims.filter(m => m.name.trim()),
    });
    setPatterns(result.patterns);
    setFeedbackSubmitted(true);
  } catch (e: any) {
    alert('提交失败: ' + e.message);
  } finally {
    setSubmitting(false);
  }
};

// 在 return 中加入（已命中维度之后）:

{/* ❌ 已标记的错误 */}
{wrongDims.length > 0 && (
  <div className="mt-6">
    <h3 className="font-semibold text-sm text-gray-700 mb-3">
      ❌ 已标记为错误
      <span className="text-gray-400 font-normal ml-1">（共 {wrongDims.length} 项）</span>
    </h3>
    <div className="space-y-3">
      {wrongDims.map((w, i) => (
        <WrongDimensionCard
          key={w.dim.dimension_id}
          dim={w.dim}
          reason={w.reason}
          onReasonChange={(reason) => {
            setWrongDims(prev => prev.map((item, idx) => idx === i ? { ...item, reason } : item));
          }}
          onUndo={() => handleUndoWrong(i)}
        />
      ))}
    </div>
  </div>
)}

{/* ⚠️ 遗漏补充 */}
<div className="mt-6">
  <h3 className="font-semibold text-sm text-gray-700 mb-3">
    ⚠️ 遗漏的维度
    <span className="text-gray-400 font-normal ml-1">（共 {missedDims.length} 项）</span>
  </h3>
  <div className="space-y-3">
    {missedDims.map((m, i) => (
      <MissedDimensionForm
        key={i}
        index={i}
        data={m}
        onChange={(data) => {
          setMissedDims(prev => prev.map((item, idx) => idx === i ? data : item));
        }}
        onRemove={() => setMissedDims(prev => prev.filter((_, idx) => idx !== i))}
      />
    ))}
    <Button variant="outline" size="sm" className="border-dashed w-full text-gray-500" onClick={addMissedDim}>
      + 再添加一项遗漏维度
    </Button>
  </div>
</div>

{/* 已存在的缺失维度（从 report.missing_dimensions 中自动添加） */}
{task?.report?.missing_dimensions && task.report.missing_dimensions.length > 0 && (
  <div className="mt-4">
    <p className="text-xs text-gray-500 mb-2">系统检测到以下维度未在文档中找到匹配内容：</p>
    <div className="flex flex-wrap gap-1.5">
      {task.report.missing_dimensions.map(dimId => (
        <span key={dimId} className="text-xs bg-yellow-100 text-yellow-700 px-2 py-0.5 rounded-full">{dimId}</span>
      ))}
    </div>
  </div>
)}

{/* 提交反馈按钮 */}
{!feedbackSubmitted && (
  <div className="mt-8 pt-4 border-t flex items-center justify-end gap-3">
    <Button variant="outline">💾 暂存草稿</Button>
    <Button
      className="bg-blue-600 hover:bg-blue-700"
      onClick={handleSubmitFeedback}
      disabled={submitting || (wrongDims.length === 0 && missedDims.filter(m => m.name.trim()).length === 0)}
    >
      {submitting ? '提交中...' : '📤 提交反馈，训练系统'}
    </Button>
  </div>
)}

{/* 候选模式审核面板 */}
{feedbackSubmitted && patterns.length > 0 && (
  <div className="mt-8 p-4 bg-blue-50 border border-blue-200 rounded-lg">
    <h3 className="font-semibold text-sm text-blue-800 mb-3">🤖 LLM 提炼的候选模式 — 请审核</h3>
    <div className="space-y-2 mb-4">
      {patterns.map((p, i) => (
        <div key={i} className="bg-white rounded p-3 text-sm">
          <div className="flex items-center gap-2 mb-1">
            <span className="font-semibold">{p.dimension_name}</span>
          </div>
          <p className="text-xs text-gray-500">关键词: {p.find_hints.join(', ')}</p>
          <p className="text-xs text-gray-500">定位: {p.locate_in.join(', ') || '(未指定)'}</p>
          <p className="text-xs text-gray-400 mt-1">理由: {p.reason}</p>
        </div>
      ))}
    </div>
    <div className="flex justify-end gap-2">
      <Button variant="outline" size="sm"
        onClick={async () => {
          await approvePatterns(taskId!, { approved: [], rejected: patterns.map((_, i) => i) });
          setPatterns([]);
        }}>
        全部拒绝
      </Button>
      <Button size="sm"
        onClick={async () => {
          await approvePatterns(taskId!, { approved: patterns.map((_, i) => i), rejected: [] });
          setPatterns([]);
        }}>
        全部批准
      </Button>
    </div>
  </div>
)}

{feedbackSubmitted && patterns.length === 0 && (
  <div className="mt-8 p-4 bg-gray-50 border rounded-lg text-center">
    <p className="text-sm text-gray-500">✅ 反馈已提交，未提炼出新候选模式</p>
  </div>
)}
```

- [ ] **Step 4: 提交**

```bash
cd d:\biaoshu_anaylise && git add frontend/src/ && git commit -m "feat: add Wrong/Missed components + feedback submit flow"
```

---

### Task B10: 集成验证 + 修复

- [ ] **Step 1: 确保后端可以启动**

```bash
cd d:\biaoshu_anaylise && pip install fastapi uvicorn python-multipart sse-starlette
cd d:\biaoshu_anaylise && python -c "from backend.main import app; print('FastAPI app created OK')"
```

Expected: 打印 "FastAPI app created OK"

- [ ] **Step 2: 启动后端验证 API 可访问**

```bash
cd d:\biaoshu_anaylise && uvicorn backend.main:app --host 0.0.0.0 --port 8000 &
sleep 2
curl -s http://localhost:8000/api/tasks | python -m json.tool
```

Expected: `{"tasks": [], "total": 0, "page": 1, "limit": 20}`

- [ ] **Step 3: 确保前端可以构建**

```bash
cd d:\biaoshu_anaylise\frontend && npm run build
```

Expected: 构建成功（可能有未使用变量的 warning，先忽略）

- [ ] **Step 4: 修复构建中发现的错误**

- [ ] **Step 5: 运行全部后端测试**

```bash
cd d:\biaoshu_anaylise && python -m pytest tests/ -x -q
```

Expected: 所有测试通过

- [ ] **Step 6: 提交**

```bash
cd d:\biaoshu_anaylise && git add -A && git commit -m "chore: integration fixes + final wiring"
```

---

## 启动方式

```bash
# 1. 启动后端
cd d:\biaoshu_anaylise
set BIDAGENT_API_KEY=your_api_key
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

# 2. 启动前端（另一个终端）
cd d:\biaoshu_anaylise\frontend
npm run dev

# 3. 浏览器打开 http://localhost:5173
```

## 附录：缺失的 shadcn 组件安装

如果 `npx shadcn@latest add` 安装的组件路径不同，调整 import 路径。标准 shadcn/ui 组件路径为：
- `@/components/ui/card`
- `@/components/ui/button`
- `@/components/ui/dialog`
- `@/components/ui/input`
- `@/components/ui/badge`
- `@/components/ui/progress`
- `@/components/ui/select`
- `@/components/ui/textarea`
- `@/components/ui/label`
- `@/components/ui/separator`
