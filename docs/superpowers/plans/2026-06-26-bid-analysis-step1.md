# 标书分析智能体 Step 1 实现计划(标书分析主能力)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建可运行的"标书分析"主流程:输入 PDF/Word/Excel 标书 → 表格感知解析 → 维度路由 → 逐 chunk 结构化提取 → 归并去重 → Critic 反向查漏 → 渲染带页码溯源的维度报告;并支持用户反馈的人工审查分层沉淀。

**Architecture:** 七层 pipeline(parsing → schema → extraction map-reduce → critic audit → render → memory → eval)。LLM 调用全部经 `LLMClient` 抽象,Tier1/2/3 路由;所有提取/审计逻辑用 `FakeLLMClient` 做 TDD,不依赖真实 API。维度库(YAML 种子 + SQLite 人工审查通过项)是单一数据源中枢。

**Tech Stack:** Python 3.11+、Pydantic v2、instructor(结构化输出)、openai SDK(OpenAI-compatible,对接 GLM)、pymupdf4llm/pymupdf(PDF)、python-docx(Word)、openpyxl(Excel)、paddleocr(扫描件 OCR,可选)、Jinja2(渲染)、sqlite3(关系库)、chromadb(向量经验库)、pytest。

**Spec:** `docs/superpowers/specs/2026-06-26-bid-analysis-agent-design.md`

---

## 文件结构

```
biaoshu_anaylise/
├── pyproject.toml
├── src/bidagent/
│   ├── __init__.py
│   ├── config.py                       # 模型分层/路径/阈值配置
│   ├── models.py                       # Pydantic 数据模型(单一来源)
│   ├── llm/
│   │   ├── __init__.py
│   │   └── client.py                   # LLMClient 协议 + OpenAICompatibleClient + FakeLLMClient
│   ├── parsing/
│   │   ├── __init__.py
│   │   ├── router.py                   # 按扩展名路由 + parse_file 总调度
│   │   ├── pdf_digital.py              # 数字 PDF(PyMuPDF4LLM)+ is_scanned_pdf 检测
│   │   ├── pdf_scanned.py             # 扫描件 OCR(PaddleOCR,可选)
│   │   ├── docx_parser.py             # Word
│   │   ├── xlsx_parser.py             # Excel → markdown 表
│   │   └── chunker.py                  # 长块切分 + 表格检测
│   ├── schema/
│   │   ├── __init__.py
│   │   ├── dimensions.yaml            # 11 维度种子(声明式)
│   │   └── dimension_lib.py           # 加载 YAML + 合并 SQLite 审查通过项
│   ├── extraction/
│   │   ├── __init__.py
│   │   ├── router.py                   # Tier1 维度↔chunk 路由(关键字/章节)
│   │   ├── extractor.py               # Tier2 逐 chunk 结构化提取(map)
│   │   └── reducer.py                  # 归并去重 + 冲突(reduce)
│   ├── audit/
│   │   ├── __init__.py
│   │   └── critic.py                   # 证据核验(确定性)+ 反向查漏(LLM)
│   ├── report/
│   │   ├── __init__.py
│   │   ├── renderer.py                 # Jinja2 渲染
│   │   └── templates/dimension_report.md.j2
│   ├── memory/
│   │   ├── __init__.py
│   │   ├── feedback_store.py          # 记录反馈 + LLM 提炼候选规律
│   │   ├── relational_store.py        # SQLite:人工审查通过的硬规则
│   │   └── vector_store.py            # Chroma:软经验
│   ├── pipeline.py                     # 编排 analyze / apply_feedback
│   ├── cli.py                          # CLI 入口
│   └── eval/
│       ├── __init__.py
│       └── gold_runner.py             # 金标集指标(recall/precision/page-accuracy)
└── tests/
    ├── conftest.py                     # FakeLLMClient fixture + 文档生成工具
    ├── test_models.py
    ├── test_llm_client.py
    ├── test_parsing/  (test_router, test_pdf, test_docx, test_xlsx, test_chunker, test_ocr)
    ├── test_schema/test_dimension_lib.py
    ├── test_extraction/ (test_router, test_extractor, test_reducer)
    ├── test_audit/test_critic.py
    ├── test_report/test_renderer.py
    ├── test_memory/ (test_feedback, test_relational, test_vector)
    ├── test_pipeline.py
    └── test_eval/test_gold_runner.py
```

**边界约定(全计划共用):**
- 数据模型一律从 `bidagent.models` 导入,禁止重复定义。
- LLM 调用一律经 `llm.client.LLMClient`,生产用 `OpenAICompatibleClient`,测试用 `FakeLLMClient`。
- Tier 字符串常量:`"tier1"`(便宜/路由)、`"tier2"`(提取)、`"tier3"`(审计/判断)。
- 解析产物统一为 `list[models.Chunk]`,每个 Chunk 携带 `page_start/page_end/section_path/chunk_type`。

---

## Task 1: 项目骨架与测试基础设施

**Files:**
- Create: `pyproject.toml`
- Create: `src/bidagent/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/test_smoke.py`

- [ ] **Step 1: 写 pyproject.toml**

```toml
[project]
name = "bidagent"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "pydantic>=2.6",
  "instructor>=1.4",
  "openai>=1.30",
  "pymupdf4llm>=0.0.17",
  "pymupdf>=1.24",
  "python-docx>=1.1",
  "openpyxl>=3.1",
  "jinja2>=3.1",
  "chromadb>=0.5",
  "pyyaml>=6.0",
]

[project.optional-dependencies]
ocr = ["paddleocr>=2.7", "paddlepaddle>=2.6"]
dev = ["pytest>=8.0", "pytest-mock>=3.12"]

[project.scripts]
bidagent = "bidagent.cli:main"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

- [ ] **Step 2: 写空包与冒烟测试**

`src/bidagent/__init__.py`:
```python
__version__ = "0.1.0"
```

`tests/test_smoke.py`:
```python
def test_package_importable():
    import bidagent
    assert bidagent.__version__ == "0.1.0"
```

`tests/conftest.py`(先放占位,后续 task 扩充):
```python
import pytest

@pytest.fixture
def fake_llm():
    from bidagent.llm.client import FakeLLMClient
    return FakeLLMClient()
```

- [ ] **Step 3: 安装并跑测试验证通过**

Run: `pip install -e ".[dev]" && pytest -q`
Expected: `1 passed`

- [ ] **Step 4: 初始化 git 并提交**

```bash
git init && echo "bidagent.db\n.bidagent_vectors/\n__pycache__/\n*.pyc\n.venv/" > .gitignore
git add -A && git commit -m "chore: project skeleton + pytest infra"
```

---

## Task 2: 核心数据模型

**Files:**
- Create: `src/bidagent/models.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_models.py
from bidagent.models import Chunk, Evidence, DimensionFinding, Conflict, Report, Feedback, DimensionSpec, CandidatePattern

def test_chunk_defaults():
    c = Chunk(id="c1", doc_id="d1", page_start=3, page_end=3, content="x")
    assert c.chunk_type == "text"
    assert c.section_path == ""

def test_dimension_finding_defaults():
    f = DimensionFinding(dimension_id="D1", dimension_name="资质", category="资格", found=True, value="一级")
    assert f.requirement_type == "信息性"
    assert f.risk_flag == "正常"
    assert f.confidence == 0.0
    assert f.evidence == []

def test_report_construct():
    r = Report(doc_id="d1", dimensions=[], missing_dimensions=["D8"], conflicts=[])
    assert r.missing_dimensions == ["D8"]

def test_dimension_spec():
    s = DimensionSpec(id="D1", name="资质", category="资格", requirement_type="实质性",
                      find_hints=["资质"], locate_in=["投标人须知"])
    assert s.find_hints == ["资质"]

def test_candidate_pattern():
    p = CandidatePattern(dimension_name="保证金", find_hints=["保证金"], locate_in=["投标人须知"], reason="常被漏")
    assert p.reason == "常被漏"
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_models.py -q`
Expected: FAIL(`cannot import name 'Chunk'`)

- [ ] **Step 3: 写实现**

```python
# src/bidagent/models.py
from typing import Literal, Optional
from pydantic import BaseModel, Field

class Chunk(BaseModel):
    id: str
    doc_id: str
    page_start: int
    page_end: int
    section_path: str = ""
    content: str
    chunk_type: Literal["text", "table"] = "text"
    table_type: Optional[str] = None  # 报价/资格/评分/None

class Evidence(BaseModel):
    page: int
    verbatim_quote: str
    chunk_id: str

class DimensionFinding(BaseModel):
    dimension_id: str
    dimension_name: str
    category: str
    found: bool
    value: str = ""
    requirement_type: Literal["实质性", "评分项", "信息性"] = "信息性"
    evidence: list[Evidence] = Field(default_factory=list)
    confidence: float = 0.0
    hidden: bool = False
    risk_flag: Literal["废标风险", "失分风险", "正常"] = "正常"

class Conflict(BaseModel):
    dimension_id: str
    description: str
    pages: list[int]

class Report(BaseModel):
    doc_id: str
    dimensions: list[DimensionFinding]
    missing_dimensions: list[str]
    conflicts: list[Conflict]
    summary: str = ""

class Feedback(BaseModel):
    doc_id: str
    missed_dimensions: list[str]
    wrong_dimensions: list[str]
    raw: str = ""

class DimensionSpec(BaseModel):
    id: str
    name: str
    category: str
    requirement_type: Literal["实质性", "评分项", "信息性"] = "信息性"
    find_hints: list[str] = Field(default_factory=list)
    locate_in: list[str] = Field(default_factory=list)
    description: str = ""

class CandidatePattern(BaseModel):
    dimension_name: str
    find_hints: list[str]
    locate_in: list[str]
    reason: str
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_models.py -q`
Expected: `5 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/models.py tests/test_models.py && git commit -m "feat(models): core pydantic data models"
```

---

## Task 3: LLM 客户端抽象(Tier 路由 + Fake)

**Files:**
- Create: `src/bidagent/config.py`
- Create: `src/bidagent/llm/__init__.py`
- Create: `src/bidagent/llm/client.py`
- Test: `tests/test_llm_client.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_llm_client.py
from bidagent.llm.client import FakeLLMClient
from bidagent.models import DimensionFinding

def test_fake_complete_uses_handler():
    client = FakeLLMClient()
    client.complete_handler = lambda prompt, tier: f"echo:{tier}"
    assert client.complete("hi", tier="tier2") == "echo:tier2"

def test_fake_extract_returns_handler_instance():
    client = FakeLLMClient()
    canned = DimensionFinding(dimension_id="D1", dimension_name="资质", category="资格", found=True, value="一级")
    client.extract_handler = lambda prompt, rm, tier: canned
    out = client.extract("prompt", DimensionFinding, tier="tier2")
    assert out.value == "一级"

def test_fake_records_calls():
    client = FakeLLMClient()
    client.complete_handler = lambda p, t: "x"
    client.complete("p", tier="tier1")
    assert client.complete_calls == [("p", "tier1")]
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_llm_client.py -q`
Expected: FAIL

- [ ] **Step 3: 写 config.py**

```python
# src/bidagent/config.py
import os

MODEL_MAP = {
    "tier1": os.getenv("BIDAGENT_TIER1_MODEL", "glm-4-flash"),
    "tier2": os.getenv("BIDAGENT_TIER2_MODEL", "glm-4"),
    "tier3": os.getenv("BIDAGENT_TIER3_MODEL", "glm-4-plus"),
}
API_BASE = os.getenv("BIDAGENT_API_BASE", "https://open.bigmodel.cn/api/paas/v4")
API_KEY = os.getenv("BIDAGENT_API_KEY", "")
DB_PATH = os.getenv("BIDAGENT_DB_PATH", "bidagent.db")
VECTOR_DIR = os.getenv("BIDAGENT_VECTOR_DIR", ".bidagent_vectors")
CHUNK_MAX_CHARS = 2000
```

- [ ] **Step 4: 写 client.py**

```python
# src/bidagent/llm/__init__.py
# (空文件)
```

```python
# src/bidagent/llm/client.py
from typing import Callable, Protocol, Type, TypeVar
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

class LLMClient(Protocol):
    def complete(self, prompt: str, tier: str = "tier2") -> str: ...
    def extract(self, prompt: str, response_model: Type[T], tier: str = "tier2") -> T: ...

class FakeLLMClient:
    """测试用:通过 handler 注入返回值。"""
    def __init__(self) -> None:
        self.complete_handler: Callable[[str, str], str] | None = None
        self.extract_handler: Callable[[str, Type[BaseModel], str], BaseModel] | None = None
        self.complete_calls: list[tuple[str, str]] = []
        self.extract_calls: list[tuple[str, type, str]] = []

    def complete(self, prompt: str, tier: str = "tier2") -> str:
        self.complete_calls.append((prompt, tier))
        return self.complete_handler(prompt, tier) if self.complete_handler else ""

    def extract(self, prompt: str, response_model: Type[T], tier: str = "tier2") -> T:
        self.extract_calls.append((prompt, response_model, tier))
        if self.extract_handler:
            return self.extract_handler(prompt, response_model, tier)  # type: ignore[return-value]
        return response_model.model_construct()  # type: ignore[return-value]

class OpenAICompatibleClient:
    """生产用:OpenAI 兼容接口(默认对接 GLM)。"""
    def __init__(self, model_map: dict[str, str], api_base: str, api_key: str) -> None:
        from openai import OpenAI
        import instructor
        self._model_map = model_map
        self._raw = OpenAI(base_url=api_base, api_key=api_key)
        self._structured = instructor.from_openai(self._raw)

    def complete(self, prompt: str, tier: str = "tier2") -> str:
        resp = self._raw.chat.completions.create(
            model=self._model_map[tier],
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.choices[0].message.content or ""

    def extract(self, prompt: str, response_model: Type[T], tier: str = "tier2") -> T:
        return self._structured.chat.completions.create(
            model=self._model_map[tier],
            response_model=response_model,
            messages=[{"role": "user", "content": prompt}],
        )
```

- [ ] **Step 5: 跑测试验证通过**

Run: `pytest tests/test_llm_client.py -q`
Expected: `3 passed`

- [ ] **Step 6: 提交**

```bash
git add src/bidagent/config.py src/bidagent/llm tests/test_llm_client.py
git commit -m "feat(llm): client abstraction with tier routing + fake"
```

---

## Task 4: 文件类型路由

**Files:**
- Create: `src/bidagent/parsing/__init__.py`
- Create: `src/bidagent/parsing/router.py`
- Test: `tests/test_parsing/test_router.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_parsing/test_router.py
import pytest
from bidagent.parsing.router import detect_type

def test_detect_pdf():
    assert detect_type("a/b.pdf") == "pdf"

def test_detect_docx():
    assert detect_type("spec.docx") == "docx"

def test_detect_xlsx():
    assert detect_type("data.xlsx") == "xlsx"

def test_detect_unsupported():
    with pytest.raises(ValueError):
        detect_type("readme.txt")
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_parsing/test_router.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/parsing/__init__.py
# (空)
```

```python
# src/bidagent/parsing/router.py
from pathlib import Path
from bidagent.models import Chunk

def detect_type(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".pdf":
        return "pdf"
    if ext in (".doc", ".docx"):
        return "docx"
    if ext in (".xls", ".xlsx"):
        return "xlsx"
    raise ValueError(f"不支持的文件类型: {ext}")

def parse_file(path: str, doc_id: str, *, enable_ocr: bool = False) -> list[Chunk]:
    """按类型路由到对应解析器。"""
    kind = detect_type(path)
    if kind == "pdf":
        from bidagent.parsing.pdf_digital import is_scanned_pdf, parse_digital_pdf
        if enable_ocr and is_scanned_pdf(path):
            from bidagent.parsing.pdf_scanned import parse_scanned_pdf
            return parse_scanned_pdf(path, doc_id)
        return parse_digital_pdf(path, doc_id)
    if kind == "docx":
        from bidagent.parsing.docx_parser import parse_docx
        return parse_docx(path, doc_id)
    if kind == "xlsx":
        from bidagent.parsing.xlsx_parser import parse_xlsx
        return parse_xlsx(path, doc_id)
    raise ValueError(f"无法解析: {kind}")
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_parsing/test_router.py -q`
Expected: `4 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/parsing/__init__.py src/bidagent/parsing/router.py tests/test_parsing/
git commit -m "feat(parsing): file-type router + dispatcher"
```

---

## Task 5: 数字 PDF 解析 + 扫描件检测

**Files:**
- Create: `src/bidagent/parsing/pdf_digital.py`
- Test: `tests/test_parsing/test_pdf.py`

- [ ] **Step 1: 写失败测试(测试内用 pymupdf 生成 1 页文本 PDF)**

```python
# tests/test_parsing/test_pdf.py
import fitz
import pytest
from bidagent.parsing.pdf_digital import is_scanned_pdf, parse_digital_pdf

@pytest.fixture
def text_pdf(tmp_path):
    p = tmp_path / "t.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "投标人须知 限价金额 100 万元")
    doc.save(str(p)); doc.close()
    return str(p)

def test_is_scanned_false_for_text_pdf(text_pdf):
    assert is_scanned_pdf(text_pdf) is False

def test_is_scanned_true_when_no_text(tmp_path, monkeypatch):
    p = tmp_path / "blank.pdf"
    doc = fitz.open(); doc.new_page(); doc.save(str(p)); doc.close()
    # 空白页无文本 → 判为扫描件
    assert is_scanned_pdf(str(p)) is True

def test_parse_digital_pdf_emits_page_chunk(text_pdf):
    chunks = parse_digital_pdf(text_pdf, "doc1")
    assert len(chunks) >= 1
    c = chunks[0]
    assert c.doc_id == "doc1"
    assert c.page_start == 1 and c.page_end == 1
    assert "限价" in c.content
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_parsing/test_pdf.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/parsing/pdf_digital.py
from pathlib import Path
import fitz
import pymupdf4llm
from bidagent.models import Chunk
from bidagent.parsing.chunker import looks_like_table

def is_scanned_pdf(path: str, min_text_chars: int = 20) -> bool:
    """任意一页有可抽文字则视为数字版;否则判为扫描件。"""
    doc = fitz.open(path)
    try:
        for page in doc:
            if len(page.get_text().strip()) >= min_text_chars:
                return False
        return True
    finally:
        doc.close()

def parse_digital_pdf(path: str, doc_id: str) -> list[Chunk]:
    pages = pymupdf4llm.to_markdown(str(path), page_chunks=True)
    chunks: list[Chunk] = []
    for idx, pg in enumerate(pages, start=1):
        text = (pg.get("text") or "") if isinstance(pg, dict) else str(pg)
        meta = pg.get("metadata") or {} if isinstance(pg, dict) else {}
        page_no = meta.get("page", idx)
        if not text.strip():
            continue
        chunks.append(Chunk(
            id=f"{doc_id}-p{page_no}",
            doc_id=doc_id,
            page_start=page_no,
            page_end=page_no,
            content=text.strip(),
            chunk_type="table" if looks_like_table(text) else "text",
        ))
    return chunks
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_parsing/test_pdf.py -q`
Expected: `3 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/parsing/pdf_digital.py tests/test_parsing/test_pdf.py
git commit -m "feat(parsing): digital PDF + scanned detection"
```

---

## Task 6: 表格检测与长块切分(chunker)

> 放在 Task 5 之后,因 pdf_digital 已依赖 `looks_like_table`。

**Files:**
- Create: `src/bidagent/parsing/chunker.py`
- Test: `tests/test_parsing/test_chunker.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_parsing/test_chunker.py
from bidagent.parsing.chunker import looks_like_table, split_chunks
from bidagent.models import Chunk

def test_looks_like_table_true():
    md = "| 项 | 权重 |\n|---|---|\n| 技术 | 40 |\n| 价格 | 30 |"
    assert looks_like_table(md) is True

def test_looks_like_table_false():
    assert looks_like_table("普通段落文字,没有竖线。") is False

def test_split_chunks_preserves_page_and_keeps_under_max():
    long_text = "段落。\n" * 500  # 很长
    c = Chunk(id="c1", doc_id="d1", page_start=2, page_end=2, content=long_text)
    out = split_chunks([c], max_chars=300)
    assert len(out) > 1
    assert all(o.page_start == 2 and o.page_end == 2 for o in out)
    assert all(len(o.content) <= 300 for o in out)

def test_split_chunks_short_unchanged():
    c = Chunk(id="c1", doc_id="d1", page_start=1, page_end=1, content="短")
    assert split_chunks([c], max_chars=300) == [c]
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_parsing/test_chunker.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/parsing/chunker.py
from bidagent.models import Chunk
from bidagent.config import CHUNK_MAX_CHARS

def looks_like_table(text: str) -> bool:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    pipe_lines = sum(1 for ln in lines if "|" in ln)
    return pipe_lines >= max(2, len(lines) // 2)

def split_chunks(chunks: list[Chunk], max_chars: int = CHUNK_MAX_CHARS) -> list[Chunk]:
    out: list[Chunk] = []
    for ch in chunks:
        if len(ch.content) <= max_chars:
            out.append(ch)
            continue
        blocks = ch.content.split("\n\n")
        cur, cur_len = "", 0
        seq = 0
        for blk in blocks:
            blk = blk.strip()
            if not blk:
                continue
            if cur_len + len(blk) + 2 > max_chars and cur:
                seq += 1
                out.append(_derive(ch, seq, cur))
                cur, cur_len = "", 0
            cur = (cur + "\n\n" + blk).strip()
            cur_len = len(cur)
        if cur.strip():
            seq += 1
            out.append(_derive(ch, seq, cur))
    return out

def _derive(parent: Chunk, seq: int, content: str) -> Chunk:
    return Chunk(
        id=f"{parent.id}-{seq}",
        doc_id=parent.doc_id,
        page_start=parent.page_start,
        page_end=parent.page_end,
        section_path=parent.section_path,
        content=content,
        chunk_type=parent.chunk_type,
        table_type=parent.table_type,
    )
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_parsing/test_chunker.py -q`
Expected: `4 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/parsing/chunker.py tests/test_parsing/test_chunker.py
git commit -m "feat(parsing): table detection + long-chunk splitter"
```

---

## Task 7: Word(.docx)解析

**Files:**
- Create: `src/bidagent/parsing/docx_parser.py`
- Test: `tests/test_parsing/test_docx.py`

> **页码说明:** Word 无稳定原生页码(分页由渲染器决定)。本任务以 `section_path`(标题路径)为主定位,`page_start/page_end` 置 0 表示"未知页",报告渲染时对 0 页显示"§章节"定位。

- [ ] **Step 1: 写失败测试(用 python-docx 生成样例)**

```python
# tests/test_parsing/test_docx.py
from docx import Document
import pytest
from bidagent.parsing.docx_parser import parse_docx

@pytest.fixture
def sample_docx(tmp_path):
    p = tmp_path / "t.docx"
    doc = Document()
    doc.add_heading("投标人须知", level=1)
    doc.add_paragraph("投标人须具备相应资质等级。")
    doc.add_heading("资格要求", level=2)
    doc.add_paragraph("项目经理不少于 3 人。")
    doc.save(str(p))
    return str(p)

def test_parse_docx_emits_chunks_with_section(sample_docx):
    chunks = parse_docx(sample_docx, "doc1")
    assert len(chunks) >= 1
    joined = "\n".join(c.content for c in chunks)
    assert "资质" in joined and "项目经理" in joined
    assert all(c.page_start == 0 for c in chunks)  # docx 无原生页码
    assert any("投标人须知" in c.section_path for c in chunks)
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_parsing/test_docx.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/parsing/docx_parser.py
from docx import Document
from bidagent.models import Chunk
from bidagent.parsing.chunker import looks_like_table

def parse_docx(path: str, doc_id: str) -> list[Chunk]:
    doc = Document(path)
    chunks: list[Chunk] = []
    section_stack: list[str] = []
    buf: list[str] = []
    seq = 0

    def flush():
        nonlocal seq
        if not buf:
            return
        content = "\n".join(buf).strip()
        buf.clear()
        if not content:
            return
        seq += 1
        chunks.append(Chunk(
            id=f"{doc_id}-{seq}",
            doc_id=doc_id,
            page_start=0, page_end=0,  # docx 无原生页码
            section_path=" / ".join(section_stack),
            content=content,
            chunk_type="table" if looks_like_table(content) else "text",
        ))

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name or "").lower()
        if "heading" in style or style.startswith("title"):
            flush()
            level = int("".join(filter(str.isdigit, para.style.name)) or "1")
            section_stack = section_stack[:level-1] + [text]
        else:
            buf.append(text)
    flush()

    # 表格逐张作为独立 chunk
    for ti, table in enumerate(doc.tables):
        rows = [" | ".join(c.text.strip() for c in row.cells) for row in table.rows]
        md = "\n".join(rows)
        if not md.strip():
            continue
        seq += 1
        chunks.append(Chunk(
            id=f"{doc_id}-tbl{seq}",
            doc_id=doc_id,
            page_start=0, page_end=0,
            section_path=" / ".join(section_stack),
            content=md,
            chunk_type="table",
        ))
    return chunks
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_parsing/test_docx.py -q`
Expected: `2 passed`(注:`test_parse_docx_emits_chunks_with_section` 单测,fixture 不会被计为测试)

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/parsing/docx_parser.py tests/test_parsing/test_docx.py
git commit -m "feat(parsing): docx parser with section-path locator"
```

---

## Task 8: Excel(.xlsx)解析 → markdown 表

**Files:**
- Create: `src/bidagent/parsing/xlsx_parser.py`
- Test: `tests/test_parsing/test_xlsx.py`

- [ ] **Step 1: 写失败测试(用 openpyxl 生成样例)**

```python
# tests/test_parsing/test_xlsx.py
from openpyxl import Workbook
import pytest
from bidagent.parsing.xlsx_parser import parse_xlsx

@pytest.fixture
def sample_xlsx(tmp_path):
    p = tmp_path / "t.xlsx"
    wb = Workbook()
    ws = wb.active; ws.title = "评分标准"
    ws.append(["评分项", "权重"]); ws.append(["技术方案", 40]); ws.append(["价格", 30])
    wb.save(str(p))
    return str(p)

def test_parse_xlsx_emits_one_table_chunk_per_sheet(sample_xlsx):
    chunks = parse_xlsx(sample_xlsx, "doc1")
    assert len(chunks) == 1
    c = chunks[0]
    assert c.chunk_type == "table"
    assert c.table_type == "评分"
    assert "技术方案" in c.content and "40" in c.content
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_parsing/test_xlsx.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/parsing/xlsx_parser.py
from openpyxl import load_workbook
from bidagent.models import Chunk

_SHEET_TYPE_KEYWORDS = {
    "评分": ["评分", "评标", "打分"],
    "资格": ["资格", "资质", "审查"],
    "报价": ["报价", "价格", "限价", "工程量"],
}

def _guess_table_type(sheet_name: str) -> str | None:
    for label, kws in _SHEET_TYPE_KEYWORDS.items():
        if any(k in sheet_name for k in kws):
            return label
    return None

def parse_xlsx(path: str, doc_id: str) -> list[Chunk]:
    wb = load_workbook(path, data_only=True)
    chunks: list[Chunk] = []
    for si, ws in enumerate(wb.worksheets, start=1):
        rows = []
        for row in ws.iter_rows(values_only=True):
            cells = ["" if c is None else str(c) for c in row]
            if any(cell.strip() for cell in cells):
                rows.append("| " + " | ".join(cells) + " |")
        if not rows:
            continue
        chunks.append(Chunk(
            id=f"{doc_id}-sheet{si}",
            doc_id=doc_id,
            page_start=0, page_end=0,  # xlsx 无页码,以 sheet 名定位
            section_path=ws.title,
            content="\n".join(rows),
            chunk_type="table",
            table_type=_guess_table_type(ws.title),
        ))
    return chunks
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_parsing/test_xlsx.py -q`
Expected: `2 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/parsing/xlsx_parser.py tests/test_parsing/test_xlsx.py
git commit -m "feat(parsing): xlsx to markdown tables with type guess"
```

---

## Task 9: 扫描件 OCR(可选,惰性导入 PaddleOCR)

**Files:**
- Create: `src/bidagent/parsing/pdf_scanned.py`
- Test: `tests/test_parsing/test_ocr.py`

- [ ] **Step 1: 写失败测试(不依赖真实 PaddleOCR,用 monkeypatch)**

```python
# tests/test_parsing/test_ocr.py
import pytest
from bidagent.parsing import pdf_scanned

def test_missing_paddle_raises_clear_error(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "paddleocr", None)
    with pytest.raises(RuntimeError, match="PaddleOCR 未安装"):
        pdf_scanned.parse_scanned_pdf("x.pdf", "d1")

def test_parse_with_stub_engine(monkeypatch, tmp_path):
    import fitz
    p = tmp_path / "scan.pdf"
    doc = fitz.open(); pg = doc.new_page(); pg.insert_text((72,72), "ignored")
    doc.save(str(p)); doc.close()
    def fake_run(path):
        return [(1, "限价金额 100 万元")]
    monkeypatch.setattr(pdf_scanned, "_run_paddle", fake_run, raising=False)
    chunks = pdf_scanned.parse_scanned_pdf(str(p), "d1")
    assert chunks and "限价" in chunks[0].content and chunks[0].page_start == 1
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_parsing/test_ocr.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/parsing/pdf_scanned.py
import fitz
from bidagent.models import Chunk

def _run_paddle(path: str):
    """真实 OCR:惰性导入。可被测试 monkeypatch 替换。"""
    try:
        from paddleocr import PaddleOCR
    except Exception as exc:
        raise RuntimeError("PaddleOCR 未安装,请安装 [ocr] extra") from exc
    ocr = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
    results = []
    doc = fitz.open(path)
    try:
        for i, page in enumerate(doc, start=1):
            res = ocr.ocr(page.get_pixmap().tobytes("png"), cls=True)
            text = ""
            for line in (res or []):
                for box, (txt, conf) in line or []:
                    text += txt + "\n"
            results.append((i, text))
        return results
    finally:
        doc.close()

def parse_scanned_pdf(path: str, doc_id: str) -> list[Chunk]:
    pages = _run_paddle(path)
    chunks: list[Chunk] = []
    for page_no, text in pages:
        if not text.strip():
            continue
        chunks.append(Chunk(
            id=f"{doc_id}-ocr{page_no}",
            doc_id=doc_id,
            page_start=page_no, page_end=page_no,
            content=text.strip(),
            chunk_type="text",
        ))
    return chunks
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_parsing/test_ocr.py -q`
Expected: `2 passed`(需可正确 monkeypatch `_run_paddle`;第一个测试用 `sys.modules` 触发导入失败路径)

> 注:Task 9 第一个测试的失败路径依赖 `import paddleocr` 抛错。若环境已装 paddleocr,该用例改为 monkeypatch `bidagent.parsing.pdf_scanned._run_paddle` 直接 `raise RuntimeError`。

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/parsing/pdf_scanned.py tests/test_parsing/test_ocr.py
git commit -m "feat(parsing): scanned PDF OCR (lazy paddleocr)"
```

---

## Task 10: 维度库种子(YAML 11 维)+ 加载器

**Files:**
- Create: `src/bidagent/schema/__init__.py`
- Create: `src/bidagent/schema/dimensions.yaml`
- Create: `src/bidagent/schema/dimension_lib.py`
- Test: `tests/test_schema/test_dimension_lib.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_schema/test_dimension_lib.py
from bidagent.schema.dimension_lib import load_dimensions

def test_load_dimensions_has_11():
    dims = load_dimensions()
    assert len(dims) == 11

def test_d8_security_deposit_exists():
    dims = {d.id: d for d in load_dimensions()}
    assert "D8" in dims
    assert dims["D8"].name == "投标保证金"
    assert dims["D8"].requirement_type == "实质性"

def test_every_dim_has_find_hints_and_locate_in():
    for d in load_dimensions():
        assert d.find_hints, f"{d.id} 缺 find_hints"
        assert d.locate_in, f"{d.id} 缺 locate_in"
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_schema/test_dimension_lib.py -q`
Expected: FAIL

- [ ] **Step 3: 写 dimensions.yaml(11 维,见 spec 第 5.2 节)**

```yaml
# src/bidagent/schema/dimensions.yaml
- id: D1
  name: 投标资格(资质/人员/业绩)
  category: 资格
  requirement_type: 实质性
  find_hints: [资质, 等级, 持有, 具备, 类似项目, 业绩, 项目经理, 技术负责人, 不少于]
  locate_in: [投标人须知, 资格审查, 资格后审]
  description: 企业资质、关键人员、业绩要求及特殊情况处理
- id: D2
  name: 最高限价(限标价)
  category: 价格
  requirement_type: 实质性
  find_hints: [最高限价, 限价, 投标报价, 超过, 控制价]
  locate_in: [投标人须知, 报价要求, 公告]
  description: 限价金额、是否公布、超限处理、含税、币种
- id: D3
  name: 工程信息/工期
  category: 技术
  requirement_type: 信息性
  find_hints: [工程概况, 工期, 开工, 完工, 竣工, 质量目标, 建设地点]
  locate_in: [项目概述, 工程量清单, 技术规格]
  description: 工程概况、地点、规模、工期、质量目标
- id: D4
  name: 合同/付款
  category: 商务
  requirement_type: 信息性
  find_hints: [付款, 预付款, 进度款, 结算, 质保金, 违约, 罚则, 合同价格]
  locate_in: [合同条款, 专用条款]
  description: 付款节点、预付、结算、质保金、违约责任
- id: D5
  name: 评选方式
  category: 技术
  requirement_type: 评分项
  find_hints: [综合评估, 最低评标价, 评分, 权重, 价格分, 否决]
  locate_in: [评标办法, 评分标准, 评分表]
  description: 评审方法、评分标准及权重、否决条款
- id: D6
  name: 截止时间
  category: 商务
  requirement_type: 实质性
  find_hints: [投标截止, 开标时间, 答疑截止, 补遗, 迟交]
  locate_in: [投标人须知, 公告]
  description: 投标截止、开标、答疑/补遗截止、迟交处理
- id: D7
  name: 其他特殊要求
  category: 商务
  requirement_type: 信息性
  find_hints: [踏勘, 答疑会, 知识产权, 保密, 语言]
  locate_in: [投标人须知, 附件]
  description: 踏勘/答疑会、知识产权、保密等其余特殊要求
- id: D8
  name: 投标保证金
  category: 商务
  requirement_type: 实质性
  find_hints: [投标保证金, 保函, 电汇, 保险, 递交, 退还]
  locate_in: [投标人须知, 投标保证金]
  description: 金额、形式、递交账户、退还条件(漏交废标)
- id: D9
  name: 投标有效期
  category: 商务
  requirement_type: 实质性
  find_hints: [投标有效期, 有效期, 天]
  locate_in: [投标人须知]
  description: 投标有效期天数与起算点
- id: D10
  name: 文件编制/封装/签章/份数
  category: 商务
  requirement_type: 实质性
  find_hints: [正本, 副本, 份数, 密封, 签字, 盖章, 电子标]
  locate_in: [投标人须知, 投标文件格式]
  description: 正副本份数、密封、签章、电子标要求(废标高发)
- id: D11
  name: 废标/否决条款汇总
  category: 法律
  requirement_type: 实质性
  find_hints: [否决, 无效, 不予受理, 废标, 拒绝]
  locate_in: [投标人须知, 评标办法, 资格审查]
  description: 散落各处的否决/无效/废标条款集中(最防御性)
```

```python
# src/bidagent/schema/__init__.py
# (空)
```

- [ ] **Step 4: 写 dimension_lib.py**

```python
# src/bidagent/schema/dimension_lib.py
from pathlib import Path
import yaml
from bidagent.models import DimensionSpec

_YAML = Path(__file__).parent / "dimensions.yaml"

def load_seed_dimensions() -> list[DimensionSpec]:
    raw = yaml.safe_load(_YAML.read_text(encoding="utf-8"))
    return [DimensionSpec(**item) for item in raw]

def load_dimensions(extra: list[DimensionSpec] | None = None) -> list[DimensionSpec]:
    """加载 YAML 种子 + 人工审查通过项(extra)。extra 优先(同 id 覆盖)。"""
    seed = load_seed_dimensions()
    if not extra:
        return seed
    by_id = {d.id: d for d in seed}
    for e in extra:
        by_id[e.id] = e
    return list(by_id.values())
```

- [ ] **Step 5: 跑测试验证通过**

Run: `pytest tests/test_schema/test_dimension_lib.py -q`
Expected: `3 passed`

- [ ] **Step 6: 提交**

```bash
git add src/bidagent/schema tests/test_schema/
git commit -m "feat(schema): 11-dimension seed library + loader"
```

---

## Task 11: 维度关系库(SQLite 审查通过项)

**Files:**
- Create: `src/bidagent/memory/__init__.py`
- Create: `src/bidagent/memory/relational_store.py`
- Test: `tests/test_memory/test_relational.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_memory/test_relational.py
from bidagent.memory.relational_store import init_db, save_approved_dimension, load_approved_dimensions
from bidagent.models import DimensionSpec

def test_save_and_load_approved(tmp_path):
    db = str(tmp_path / "t.db")
    init_db(db)
    spec = DimensionSpec(id="D12", name="履约保证金", category="商务", requirement_type="实质性",
                         find_hints=["履约保证金"], locate_in=["合同条款"])
    save_approved_dimension(spec, db, approved_by="reviewer1")
    loaded = load_approved_dimensions(db)
    assert len(loaded) == 1
    assert loaded[0].id == "D12" and loaded[0].name == "履约保证金"

def test_load_empty_when_no_rows(tmp_path):
    db = str(tmp_path / "t.db")
    init_db(db)
    assert load_approved_dimensions(db) == []
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_memory/test_relational.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/memory/__init__.py
# (空)
```

```python
# src/bidagent/memory/relational_store.py
import json
import sqlite3
from bidagent.models import DimensionSpec

def _connect(db: str) -> sqlite3.Connection:
    return sqlite3.connect(db)

def init_db(db: str) -> None:
    with _connect(db) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS approved_dimensions (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                approved_by TEXT,
                approved_at TEXT
            )
        """)

def save_approved_dimension(spec: DimensionSpec, db: str, approved_by: str = "") -> None:
    init_db(db)
    with _connect(db) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO approved_dimensions(id, payload, approved_by) VALUES (?,?,?)",
            (spec.id, spec.model_dump_json(), approved_by),
        )

def load_approved_dimensions(db: str) -> list[DimensionSpec]:
    init_db(db)
    with _connect(db) as conn:
        rows = conn.execute("SELECT payload FROM approved_dimensions").fetchall()
    return [DimensionSpec.model_validate_json(r[0]) for r in rows]
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_memory/test_relational.py -q`
Expected: `2 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/memory/__init__.py src/bidagent/memory/relational_store.py tests/test_memory/
git commit -m "feat(memory): sqlite store for human-approved dimensions"
```

---

## Task 12: Tier1 维度↔chunk 路由(关键字/章节)

**Files:**
- Create: `src/bidagent/extraction/__init__.py`
- Create: `src/bidagent/extraction/router.py`
- Test: `tests/test_extraction/test_router.py`

> **设计:** MVP 用确定性"关键字 + 章节"过滤做廉价路由(测试不依赖 LLM)。`locate_in` 匹配 `section_path`,`find_hints` 匹配 `content`。命中任一即把该 chunk 路由到该维度。预留 LLM 分类器 seam(后续可替换)。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_extraction/test_router.py
from bidagent.extraction.router import route_chunks_to_dimensions
from bidagent.models import Chunk, DimensionSpec

def _dim(id, hints, locate):
    return DimensionSpec(id=id, name=id, category="x", find_hints=hints, locate_in=locate)

def test_route_by_find_hint():
    dims = [_dim("D2", ["限价"], ["投标人须知"])]
    chunks = [Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="最高限价 100 万")]
    r = route_chunks_to_dimensions(chunks, dims)
    assert r["D2"] == ["c1"]

def test_route_by_section_path():
    dims = [_dim("D5", ["评分"], ["评标办法"])]
    chunks = [Chunk(id="c2", doc_id="d", page_start=2, page_end=2, section_path="评标办法", content="正文")]
    r = route_chunks_to_dimensions(chunks, dims)
    assert r["D5"] == ["c2"]

def test_no_match_returns_empty_list():
    dims = [_dim("D2", ["限价"], ["报价要求"])]
    chunks = [Chunk(id="c3", doc_id="d", page_start=1, page_end=1, content="无关内容")]
    r = route_chunks_to_dimensions(chunks, dims)
    assert r["D2"] == []
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_extraction/test_router.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/extraction/__init__.py
# (空)
```

```python
# src/bidagent/extraction/router.py
from bidagent.models import Chunk, DimensionSpec

def route_chunks_to_dimensions(
    chunks: list[Chunk], dimensions: list[DimensionSpec]
) -> dict[str, list[str]]:
    routing: dict[str, list[str]] = {d.id: [] for d in dimensions}
    for d in dimensions:
        for ch in chunks:
            if _matches(ch, d):
                routing[d.id].append(ch.id)
    return routing

def _matches(chunk: Chunk, dim: DimensionSpec) -> bool:
    text = chunk.content
    section = chunk.section_path or ""
    if any(kw in section for kw in dim.locate_in):
        return True
    if any(kw in text for kw in dim.find_hints):
        return True
    # 评分类维度:任何 table_type 命中 locate_in 关键字也算
    if chunk.table_type and any(chunk.table_type in kw or kw in chunk.table_type for kw in dim.locate_in):
        return True
    return False

def chunk_map(chunks: list[Chunk]) -> dict[str, Chunk]:
    return {c.id: c for c in chunks}
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_extraction/test_router.py -q`
Expected: `3 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/extraction/__init__.py src/bidagent/extraction/router.py tests/test_extraction/
git commit -m "feat(extraction): tier1 keyword/section dimension router"
```

---

## Task 13: Tier2 逐 chunk 结构化提取(map)

**Files:**
- Create: `src/bidagent/extraction/extractor.py`
- Test: `tests/test_extraction/test_extractor.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_extraction/test_extractor.py
from bidagent.extraction.extractor import extract_from_chunks, build_prompt
from bidagent.extraction.router import chunk_map
from bidagent.llm.client import FakeLLMClient
from bidagent.models import Chunk, DimensionSpec, DimensionFinding, Evidence

def _dim():
    return DimensionSpec(id="D2", name="最高限价", category="价格", requirement_type="实质性",
                         find_hints=["限价"], locate_in=["报价要求"])

def test_build_prompt_contains_dimension_and_chunk():
    d = _dim()
    c = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万")
    p = build_prompt(d, c)
    assert "最高限价" in p and "限价 100 万" in p and "页码" in p

def test_extract_uses_llm_and_tags_dimension():
    d = _dim()
    c = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万")
    llm = FakeLLMClient()
    canned = DimensionFinding(dimension_id="D2", dimension_name="最高限价", category="价格",
                              found=True, value="100 万元", requirement_type="实质性",
                              evidence=[Evidence(page=1, verbatim_quote="限价 100 万", chunk_id="c1")],
                              confidence=0.9, risk_flag="废标风险")
    llm.extract_handler = lambda prompt, rm, tier: canned
    findings = extract_from_chunks({"D2": ["c1"]}, chunk_map([c]), [d], llm)
    assert len(findings) == 1
    assert findings[0].value == "100 万元"
    assert llm.extract_calls and llm.extract_calls[0][2] == "tier2"
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_extraction/test_extractor.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/extraction/extractor.py
from bidagent.models import Chunk, DimensionSpec, DimensionFinding
from bidagent.llm.client import LLMClient

def build_prompt(dim: DimensionSpec, chunk: Chunk) -> str:
    return (
        f"你是招标文件分析专家。请从下面这一段标书内容中,提取维度【{dim.name}】的要求。\n"
        f"维度说明:{dim.description or '(无)'}\n"
        f"该维度属【{dim.requirement_type}】要求。\n\n"
        f"标书内容(页码 {chunk.page_start}-{chunk.page_end},章节「{chunk.section_path or '未知'}」):\n"
        f"\"\"\"\n{chunk.content}\n\"\"\"\n\n"
        f"要求:\n"
        f"1) 若该段提到了本维度,found=true,并在 value 写明具体要求;evidence 必须给出本段原文逐字引用(verbatim_quote)与页码(page={chunk.page_start})和 chunk_id={chunk.id}。\n"
        f"2) 若未提到,found=false,其余字段留空。\n"
        f"3) verbatim_quote 必须是上面内容的精确子串,不得改写或臆造。\n"
        f"4) dimension_id 填 {dim.id},dimension_name 填 {dim.name},category 填 {dim.category}。"
    )

def extract_from_chunks(
    routing: dict[str, list[str]],
    chunks_by_id: dict[str, Chunk],
    dimensions: list[DimensionSpec],
    llm: LLMClient,
) -> list[DimensionFinding]:
    dims_by_id = {d.id: d for d in dimensions}
    findings: list[DimensionFinding] = []
    for dim_id, chunk_ids in routing.items():
        dim = dims_by_id[dim_id]
        for cid in chunk_ids:
            chunk = chunks_by_id[cid]
            f = llm.extract(build_prompt(dim, chunk), DimensionFinding, tier="tier2")
            f.dimension_id = dim.id
            f.dimension_name = dim.name
            f.category = dim.category
            if dim.requirement_type and not f.requirement_type:
                f.requirement_type = dim.requirement_type
            for _e in f.evidence:  # 回填溯源元数据,保证页码/chunk_id 可靠
                if not _e.chunk_id:
                    _e.chunk_id = chunk.id
                if not _e.page:
                    _e.page = chunk.page_start
            findings.append(f)
    return findings
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_extraction/test_extractor.py -q`
Expected: `2 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/extraction/extractor.py tests/test_extraction/test_extractor.py
git commit -m "feat(extraction): tier2 per-chunk structured extraction"
```

---

## Task 14: 归并去重 + 冲突(reduce)

**Files:**
- Create: `src/bidagent/extraction/reducer.py`
- Test: `tests/test_extraction/test_reducer.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_extraction/test_reducer.py
from bidagent.extraction.reducer import reduce_findings
from bidagent.models import DimensionFinding, Evidence

def _f(dim_id, value, page, conf, found=True):
    return DimensionFinding(dimension_id=dim_id, dimension_name=dim_id, category="x", found=found,
                            value=value, confidence=conf,
                            evidence=[Evidence(page=page, verbatim_quote=value, chunk_id=f"c{page}")])

def test_merge_same_dim_dedupes_evidence_and_max_conf():
    fs = [_f("D2", "100 万", 1, 0.8), _f("D2", "100 万", 3, 0.9)]
    merged, conflicts = reduce_findings(fs)
    assert len(merged) == 1
    assert merged[0].confidence == 0.9
    assert len(merged[0].evidence) == 2  # 不同页/不同引用

def test_conflict_when_different_values():
    fs = [_f("D2", "100 万", 1, 0.8), _f("D2", "120 万", 3, 0.7)]
    merged, conflicts = reduce_findings(fs)
    assert len(conflicts) == 1
    assert conflicts[0].dimension_id == "D2"
    assert set(conflicts[0].pages) == {1, 3}

def test_found_false_kept_as_missing_signal():
    fs = [_f("D8", "", 0, 0.0, found=False)]
    merged, conflicts = reduce_findings(fs)
    assert merged[0].found is False
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_extraction/test_reducer.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/extraction/reducer.py
from bidagent.models import DimensionFinding, Conflict

def reduce_findings(
    findings: list[DimensionFinding],
) -> tuple[list[DimensionFinding], list[Conflict]]:
    by_dim: dict[str, list[DimensionFinding]] = {}
    for f in findings:
        by_dim.setdefault(f.dimension_id, []).append(f)

    merged: list[DimensionFinding] = []
    conflicts: list[Conflict] = []
    for dim_id, group in by_dim.items():
        positives = [g for g in group if g.found]
        if positives:
            base = max(positives, key=lambda g: g.confidence).model_copy(deep=True)
            # 合并 evidence(按 (page, quote) 去重)
            seen, ev = set(), []
            for g in positives:
                for e in g.evidence:
                    key = (e.page, e.verbatim_quote)
                    if key not in seen:
                        seen.add(key); ev.append(e)
            base.evidence = ev
            base.confidence = max(g.confidence for g in positives)
            distinct_values = {g.value for g in positives if g.value}
            if len(distinct_values) > 1:
                conflicts.append(Conflict(
                    dimension_id=dim_id,
                    description=f"维度 {dim_id} 在多处出现不一致取值: {sorted(distinct_values)}",
                    pages=sorted({e.page for g in positives for e in g.evidence}),
                ))
            merged.append(base)
        else:
            # 全部 found=false → 保留一条作为"未找到"信号
            merged.append(group[0].model_copy(deep=True))
    return merged, conflicts
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_extraction/test_reducer.py -q`
Expected: `3 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/extraction/reducer.py tests/test_extraction/test_reducer.py
git commit -m "feat(extraction): merge/dedupe + conflict detection"
```

---

## Task 15: Critic 审计(确定性证据核验 + LLM 反向查漏)

**Files:**
- Create: `src/bidagent/audit/__init__.py`
- Create: `src/bidagent/audit/critic.py`
- Test: `tests/test_audit/test_critic.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_audit/test_critic.py
from bidagent.audit.critic import verify_evidence, audit_report
from bidagent.llm.client import FakeLLMClient
from bidagent.models import Chunk, DimensionFinding, Evidence, Report, DimensionSpec

def test_verify_evidence_flags_hallucinated_quote():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万元整")
    f = DimensionFinding(dimension_id="D2", dimension_name="x", category="x", found=True, value="100",
                         evidence=[Evidence(page=1, verbatim_quote="臆造的引用文字", chunk_id="c1")])
    bad = verify_evidence([f], {"c1": chunk})
    assert ("D2", "臆造的引用文字") in [(b[0], b[1]) for b in bad]

def test_verify_evidence_passes_real_quote():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="限价 100 万元整")
    f = DimensionFinding(dimension_id="D2", dimension_name="x", category="x", found=True, value="100",
                         evidence=[Evidence(page=1, verbatim_quote="限价 100 万元整", chunk_id="c1")])
    assert verify_evidence([f], {"c1": chunk}) == []

def test_audit_report_drops_unverified_and_llm_fills_missing():
    chunk = Chunk(id="c1", doc_id="d", page_start=1, page_end=1, content="保证金 50 万元")
    f = DimensionFinding(dimension_id="D8", dimension_name="保证金", category="商务", found=True, value="50",
                         evidence=[Evidence(page=1, verbatim_quote="不存在的引用", chunk_id="c1")],
                         confidence=0.9)
    dim = DimensionSpec(id="D8", name="保证金", category="商务", requirement_type="实质性",
                        find_hints=["保证金"], locate_in=["投标人须知"])
    report = Report(doc_id="d", dimensions=[f], missing_dimensions=[], conflicts=[])
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: rm(dimension_id="D8", dimension_name="保证金",
                                                       category="商务", found=True, value="50万元",
                                                       evidence=[Evidence(page=1, verbatim_quote="保证金 50 万元", chunk_id="c1")],
                                                       confidence=0.8)
    out = audit_report(report, [chunk], [dim], llm)
    # 被核验证伪的 finding 经 LLM 复查后修正,quote 变为真实子串
    d8 = next(d for d in out.dimensions if d.dimension_id == "D8")
    assert "保证金 50 万元" in d8.evidence[0].verbatim_quote
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_audit/test_critic.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/audit/__init__.py
# (空)
```

```python
# src/bidagent/audit/critic.py
from bidagent.models import Chunk, DimensionFinding, DimensionSpec, Report
from bidagent.llm.client import LLMClient

def verify_evidence(
    findings: list[DimensionFinding], chunks_by_id: dict[str, Chunk]
) -> list[tuple[str, str]]:
    """确定性核验:每条 evidence 的 quote 必须是所属 chunk 内容的子串。返回伪证 (dim_id, quote)。"""
    bad: list[tuple[str, str]] = []
    for f in findings:
        for e in f.evidence:
            chunk = chunks_by_id.get(e.chunk_id)
            if chunk is None or _normalize(e.verbatim_quote) not in _normalize(chunk.content):
                bad.append((f.dimension_id, e.verbatim_quote))
    return bad

def _normalize(s: str) -> str:
    return "".join(s.split())

def audit_report(
    report: Report, chunks: list[Chunk], dimensions: list[DimensionSpec], llm: LLMClient
) -> Report:
    chunks_by_id = {c.id: c for c in chunks}
    dims_by_id = {d.id: d for d in dimensions}
    bad_quotes = {qid for qid, _ in verify_evidence(report.dimensions, chunks_by_id)}

    new_dims: list[DimensionFinding] = []
    for f in report.dimensions:
        has_bad = any((f.dimension_id, e.verbatim_quote) in bad_quotes for e in f.evidence)
        if has_bad:
            # 反向查漏:让 LLM 在相关 chunk 上复查该维度是否真的存在
            rechecked = _llm_recheck(f, dims_by_id.get(f.dimension_id), chunks, llm)
            new_dims.append(rechecked)
        else:
            new_dims.append(f)
    report.dimensions = new_dims
    return report

def _llm_recheck(
    f: DimensionFinding, dim: DimensionSpec | None, chunks: list[Chunk], llm: LLMClient
) -> DimensionFinding:
    corpus = "\n\n".join(f"[页{c.page_start} chunk={c.id}] {c.content}" for c in chunks)
    dim = dim or DimensionSpec(id=f.dimension_id, name=f.dimension_name, category=f.category)
    prompt = (
        f"反向查漏:请确认下面标书中【是否】提到了维度【{dim.name}】。"
        f"若提到,found=true,给出精确子串引用(verbatim_quote)、页码、chunk_id;若确实没提到,found=false。\n\n"
        f"{corpus}\n\n"
        f"dimension_id={dim.id},dimension_name={dim.name},category={dim.category}。"
    )
    out = llm.extract(prompt, DimensionFinding, tier="tier3")
    out.dimension_id = dim.id
    return out
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_audit/test_critic.py -q`
Expected: `3 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/audit tests/test_audit/
git commit -m "feat(audit): deterministic evidence verify + llm reverse-omission check"
```

---

## Task 16: 报告渲染(Jinja2 + 页码溯源)

**Files:**
- Create: `src/bidagent/report/__init__.py`
- Create: `src/bidagent/report/templates/dimension_report.md.j2`
- Create: `src/bidagent/report/renderer.py`
- Test: `tests/test_report/test_renderer.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_report/test_renderer.py
from bidagent.report.renderer import render_report
from bidagent.models import DimensionFinding, Evidence, Report, Conflict

def test_render_includes_value_page_and_quote():
    f = DimensionFinding(dimension_id="D2", dimension_name="最高限价", category="价格", found=True,
                         value="100 万元", requirement_type="实质性", risk_flag="废标风险",
                         evidence=[Evidence(page=3, verbatim_quote="限价 100 万", chunk_id="c1")],
                         confidence=0.9)
    r = Report(doc_id="doc1", dimensions=[f], missing_dimensions=["D8"], conflicts=[])
    md = render_report(r)
    assert "最高限价" in md
    assert "100 万元" in md
    assert "P3" in md or "页 3" in md or "第 3 页" in md
    assert "限价 100 万" in md
    assert "D8" in md  # 缺失维度

def test_render_flags_conflicts():
    r = Report(doc_id="d", dimensions=[], missing_dimensions=[],
               conflicts=[Conflict(dimension_id="D2", description="不一致", pages=[1, 3])])
    md = render_report(r)
    assert "不一致" in md
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_report/test_renderer.py -q`
Expected: FAIL

- [ ] **Step 3: 写模板**

```python
# src/bidagent/report/__init__.py
# (空)
```

```jinja
{# src/bidagent/report/templates/dimension_report.md.j2 #}
# 标书分析报告 · {{ report.doc_id }}

## 一、要点维度
{% for d in report.dimensions %}
### {{ d.dimension_id }} · {{ d.dimension_name }}
- **类别**: {{ d.category }} | **要求类型**: {{ d.requirement_type }} | **风险**: {{ d.risk_flag }} | **置信度**: {{ "%.0f"|format(d.confidence * 100) }}%
- **是否找到**: {{ "✅ 是" if d.found else "❌ 否" }}
{% if d.value %}- **内容**: {{ d.value }}{% endif %}
{% for e in d.evidence %}
  - 📄 来源: 第 {{ e.page }} 页 · `{{ e.verbatim_quote }}` (chunk={{ e.chunk_id }})
{% endfor %}
{% endfor %}

## 二、未找到 / 可能遗漏维度
{% for m in report.missing_dimensions %}- ⚠️ {{ m }}
{% else %}- (无)
{% endfor %}

## 三、冲突(同一维度多处不一致)
{% for c in report.conflicts %}- ⚠️ {{ c.dimension_id }}: {{ c.description }}(页 {{ c.pages }})
{% else %}- (无)
{% endfor %}
```

```python
# src/bidagent/report/renderer.py
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from bidagent.models import Report

_TPL_DIR = Path(__file__).parent / "templates"
_env = Environment(loader=FileSystemLoader(str(_TPL_DIR)), trim_blocks=True, lstrip_blocks=True)

def render_report(report: Report) -> str:
    return _env.get_template("dimension_report.md.j2").render(report=report)
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_report/test_renderer.py -q`
Expected: `2 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/report tests/test_report/
git commit -m "feat(report): jinja2 dimension report with page traceability"
```

---

## Task 17: 反馈记录 + LLM 提炼候选规律

**Files:**
- Create: `src/bidagent/memory/feedback_store.py`
- Test: `tests/test_memory/test_feedback.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_memory/test_feedback.py
from bidagent.memory.feedback_store import extract_candidate_patterns
from bidagent.llm.client import FakeLLMClient
from bidagent.models import CandidatePattern, Feedback

def test_extract_patterns_uses_llm_tier3():
    llm = FakeLLMClient()
    canned = CandidatePattern(dimension_name="履约保证金", find_hints=["履约保证金"],
                              locate_in=["合同条款"], reason="反馈常漏此维度")
    # extract 返回多个:用一个包装 list 的 model
    from bidagent.models import BaseModel
    llm.extract_handler = lambda prompt, rm, tier: rm(patterns=[canned])
    fb = Feedback(doc_id="d", missed_dimensions=["履约保证金未提取"], wrong_dimensions=[], raw="raw")
    out = extract_candidate_patterns(fb, llm)
    assert len(out) == 1
    assert out[0].dimension_name == "履约保证金"
    assert llm.extract_calls[0][2] == "tier3"
```

> 需在 `models.py` 增加 `PatternList` 包装模型,见 Step 3。

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_memory/test_feedback.py -q`
Expected: FAIL

- [ ] **Step 3: 在 models.py 追加 PatternList**

在 `src/bidagent/models.py` 末尾追加:
```python
class PatternList(BaseModel):
    patterns: list[CandidatePattern] = Field(default_factory=list)
```

- [ ] **Step 4: 写 feedback_store.py**

```python
# src/bidagent/memory/feedback_store.py
from bidagent.models import Feedback, CandidatePattern, PatternList
from bidagent.llm.client import LLMClient

def extract_candidate_patterns(feedback: Feedback, llm: LLMClient) -> list[CandidatePattern]:
    prompt = (
        "你是招标分析复盘专家。下面是用户对一份标书分析结果的反馈(漏掉的/错误的维度)。\n"
        "请把反馈提炼成【可复用的候选规律】,每条给出:dimension_name(维度名)、"
        "find_hints(典型标志词列表)、locate_in(应在哪些章节/表类型找)、reason(为何重要)。\n"
        "只输出确有规律的内容,不要臆造。\n\n"
        f"漏掉的维度: {feedback.missed_dimensions}\n"
        f"错误的维度: {feedback.wrong_dimensions}\n"
        f"原始反馈: {feedback.raw}\n"
    )
    result = llm.extract(prompt, PatternList, tier="tier3")
    return result.patterns
```

- [ ] **Step 5: 跑测试验证通过**

Run: `pytest tests/test_memory/test_feedback.py -q`
Expected: `1 passed`

- [ ] **Step 6: 提交**

```bash
git add src/bidagent/models.py src/bidagent/memory/feedback_store.py tests/test_memory/test_feedback.py
git commit -m "feat(memory): feedback record + llm candidate-pattern extraction"
```

---

## Task 18: 软经验向量库(Chroma)

**Files:**
- Create: `src/bidagent/memory/vector_store.py`
- Test: `tests/test_memory/test_vector.py`

> **用途:** 存"人工审查未通过/或软经验"案例;下次分析时按语义召回提示。也供 Step 2 经验库复用。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_memory/test_vector.py
from bidagent.memory.vector_store import ExperienceStore

def test_add_and_query_returns_relevant(tmp_path):
    store = ExperienceStore(str(tmp_path / "vdb"))
    store.add_experience("履约保证金常在合同专用条款,易漏", {"dim": "履约保证金"})
    store.add_experience("评分表的客观分要逐项核对", {"dim": "D5"})
    hits = store.query_experience("保证金相关经验", k=1)
    assert len(hits) == 1
    assert "保证金" in hits[0]
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_memory/test_vector.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/memory/vector_store.py
import chromadb

class ExperienceStore:
    def __init__(self, persist_dir: str, collection: str = "experience") -> None:
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._col = self._client.get_or_create_collection(collection)
        self._seq = 0

    def add_experience(self, text: str, meta: dict | None = None) -> None:
        self._seq += 1
        self._col.add(ids=[f"exp{self._seq}"], documents=[text], metadatas=[meta or {}])

    def query_experience(self, query: str, k: int = 3) -> list[str]:
        if self._col.count() == 0:
            return []
        res = self._col.query(query_texts=[query], n_results=min(k, self._col.count()))
        return (res.get("documents") or [[]])[0]
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_memory/test_vector.py -q`
Expected: `1 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/memory/vector_store.py tests/test_memory/test_vector.py
git commit -m "feat(memory): chroma experience vector store"
```

---

## Task 19: Pipeline 编排

**Files:**
- Create: `src/bidagent/pipeline.py`
- Test: `tests/test_pipeline.py`

- [ ] **Step 1: 写失败测试(端到端用 FakeLLM,模拟"找到 D2、漏 D8 后 critic 不补")**

```python
# tests/test_pipeline.py
import fitz, pytest
from bidagent.pipeline import analyze
from bidagent.llm.client import FakeLLMClient
from bidagent.models import DimensionFinding, Evidence

@pytest.fixture
def tender_pdf(tmp_path):
    p = tmp_path / "tender.pdf"
    doc = fitz.open(); pg = doc.new_page()
    pg.insert_text((72,72), "投标人须知 最高限价 100 万元 评分办法 综合评估法")
    doc.save(str(p)); doc.close()
    return str(p)

def test_analyze_full_pipeline(tender_pdf):
    llm = FakeLLMClient()
    def handler(prompt, rm, tier):
        if rm.__name__ != "DimensionFinding":
            return rm()
        if "维度【最高限价】" in prompt:
            return DimensionFinding(dimension_id="D2", dimension_name="最高限价", category="价格",
                found=True, value="100万元", requirement_type="实质性",
                evidence=[Evidence(page=1, verbatim_quote="最高限价 100 万元", chunk_id="doc0-p1")],
                confidence=0.9, risk_flag="废标风险")
        # 其余维度:未找到(且 critic 反向查漏也判否)
        return DimensionFinding(dimension_id="?", dimension_name="?", category="x", found=False)
    llm.extract_handler = handler
    report = analyze([tender_pdf], llm, enable_ocr=False)
    assert report.doc_id
    ids = [d.dimension_id for d in report.dimensions]
    assert "D2" in ids
    # D8 保证金标书里没有 → 应进 missing 或 found=false
    assert "D8" in report.missing_dimensions or any(d.dimension_id == "D8" and not d.found for d in report.dimensions)
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_pipeline.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/pipeline.py
from bidagent.models import Report, DimensionFinding, Feedback
from bidagent.llm.client import LLMClient
from bidagent.config import DB_PATH
from bidagent.parsing.router import parse_file
from bidagent.parsing.chunker import split_chunks
from bidagent.schema.dimension_lib import load_dimensions
from bidagent.memory.relational_store import load_approved_dimensions
from bidagent.extraction.router import route_chunks_to_dimensions, chunk_map
from bidagent.extraction.extractor import extract_from_chunks
from bidagent.extraction.reducer import reduce_findings
from bidagent.audit.critic import audit_report

def _all_chunks(chunks: list) -> dict[str, object]:
    return {c.id: c for c in chunks}

def analyze(
    paths: list[str],
    llm: LLMClient,
    *,
    enable_ocr: bool = False,
    db_path: str = DB_PATH,
) -> Report:
    all_chunks = []
    for i, path in enumerate(paths):
        doc_id = f"doc{i}"
        all_chunks.extend(parse_file(path, doc_id, enable_ocr=enable_ocr))
    all_chunks = split_chunks(all_chunks)

    dimensions = load_dimensions(extra=load_approved_dimensions(db_path))
    routing = route_chunks_to_dimensions(all_chunks, dimensions)

    findings = extract_from_chunks(routing, _all_chunks(all_chunks), dimensions, llm)
    merged, conflicts = reduce_findings(findings)

    # 维度未命中任何 chunk → 视为缺失,直接入 missing
    missing = [d.id for d in dimensions if not routing.get(d.id)]
    report = Report(doc_id=",".join(f"doc{i}" for i in range(len(paths))),
                    dimensions=merged, missing_dimensions=missing, conflicts=conflicts)
    report = audit_report(report, all_chunks, dimensions, llm)
    return report
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_pipeline.py -q`
Expected: `1 passed`

> 若 critic 对 found=false 的维度也调用 LLM 反查(因 `audit_report` 只对"有伪证"的 finding 触发 LLM),missing 维度不触发额外 LLM 调用。若你希望对 missing 维度也强制反向查漏一遍(更高 recall、更贵),在 `audit_report` 后追加:
> ```python
> for mid in list(report.missing_dimensions):
>     ...对每个 missing 维度调一次 _llm_recheck...
> ```
> v1 默认不开启(成本控制),作为配置项 `aggressive_omit_check` 留 seam。

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/pipeline.py tests/test_pipeline.py
git commit -m "feat(pipeline): end-to-end analyze orchestration"
```

---

## Task 20: CLI 入口

**Files:**
- Create: `src/bidagent/cli.py`
- Test: `tests/test_cli.py`

- [ ] **Step 1: 写失败测试(命令行冒烟)**

```python
# tests/test_cli.py
import subprocess, sys, fitz, pytest, os

@pytest.fixture
def tender_pdf(tmp_path):
    p = tmp_path / "t.pdf"
    doc = fitz.open(); pg = doc.new_page(); pg.insert_text((72,72), "最高限价 100 万元")
    doc.save(str(p)); doc.close()
    return str(p)

def test_cli_smoke_without_api_key(tender_pdf, tmp_path, monkeypatch):
    # 无 API key → 应给出清晰错误而非堆栈
    env = os.environ.copy(); env.pop("BIDAGENT_API_KEY", None)
    proc = subprocess.run(
        [sys.executable, "-m", "bidagent.cli", tender_pdf, "--db", str(tmp_path/"t.db")],
        capture_output=True, text=True, env=env,
    )
    assert proc.returncode != 0
    assert "API_KEY" in proc.stdout or "API_KEY" in proc.stderr or "未配置" in proc.stderr
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_cli.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/cli.py
import argparse
import sys
from bidagent.config import API_BASE, API_KEY, DB_PATH, MODEL_MAP, VECTOR_DIR
from bidagent.llm.client import OpenAICompatibleClient

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bidagent", description="标书分析智能体")
    parser.add_argument("files", nargs="+", help="标书文件路径(PDF/Word/Excel)")
    parser.add_argument("--ocr", action="store_true", help="启用扫描件 OCR")
    parser.add_argument("--db", default=DB_PATH)
    args = parser.parse_args(argv)

    if not API_KEY:
        print("错误: 未配置 BIDAGENT_API_KEY 环境变量。", file=sys.stderr)
        return 2

    llm = OpenAICompatibleClient(MODEL_MAP, API_BASE, API_KEY)
    from bidagent.pipeline import analyze
    from bidagent.report.renderer import render_report
    report = analyze(args.files, llm, enable_ocr=args.ocr, db_path=args.db)
    print(render_report(report))
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_cli.py -q`
Expected: `1 passed`

- [ ] **Step 5: 提交**

```bash
git add src/bidagent/cli.py tests/test_cli.py
git commit -m "feat(cli): command-line entry point"
```

---

## Task 21: 评测金标集指标(recall/precision/page-accuracy)

**Files:**
- Create: `src/bidagent/eval/__init__.py`
- Create: `src/bidagent/eval/gold_runner.py`
- Test: `tests/test_eval/test_gold_runner.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_eval/test_gold_runner.py
from bidagent.eval.gold_runner import compute_metrics

def test_perfect_match():
    preds = {"D2": {"found": True, "pages": {3}}, "D8": {"found": False, "pages": set()}}
    gold = {"D2": {"found": True, "pages": {3}}, "D8": {"found": False, "pages": set()}}
    m = compute_metrics(preds, gold)
    assert m.recall == 1.0 and m.precision == 1.0 and m.page_accuracy == 1.0

def test_miss_lowers_recall():
    preds = {"D2": {"found": True, "pages": {3}}}  # 漏了 D8
    gold = {"D2": {"found": True, "pages": {3}}, "D8": {"found": True, "pages": {5}}}
    m = compute_metrics(preds, gold)
    assert m.recall == 0.5  # 2 个正例只找到 1 个

def test_page_accuracy_partial():
    preds = {"D2": {"found": True, "pages": {3, 7}}}
    gold = {"D2": {"found": True, "pages": {3}}}
    m = compute_metrics(preds, gold)
    assert m.page_accuracy == 0.5  # 命中 3,误报 7
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_eval/test_gold_runner.py -q`
Expected: FAIL

- [ ] **Step 3: 写实现**

```python
# src/bidagent/eval/__init__.py
# (空)
```

```python
# src/bidagent/eval/gold_runner.py
from pydantic import BaseModel

class MetricsResult(BaseModel):
    recall: float
    precision: float
    page_accuracy: float

def compute_metrics(
    predictions: dict[str, dict], gold: dict[str, dict]
) -> MetricsResult:
    gold_pos = {k for k, v in gold.items() if v["found"]}
    pred_pos = {k for k, v in predictions.items() if v["found"]}
    tp = gold_pos & pred_pos
    recall = len(tp) / len(gold_pos) if gold_pos else 1.0
    precision = len(tp) / len(pred_pos) if pred_pos else 1.0

    # 页码准确率:对 TP 维度,预测页与金标页的交并比均值
    ious = []
    for k in tp:
        gp = set(gold[k]["pages"]); pp = set(predictions[k]["pages"])
        union = gp | pp
        ious.append(len(gp & pp) / len(union) if union else 1.0)
    page_accuracy = sum(ious) / len(ious) if ious else 1.0
    return MetricsResult(recall=recall, precision=precision, page_accuracy=page_accuracy)
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_eval/test_gold_runner.py -q`
Expected: `3 passed`

- [ ] **Step 5: 写金标运行脚本(真实 LLM,手动跑)**

追加到 `gold_runner.py`:
```python
def run_gold(gold_path: str, files: list[str], llm) -> MetricsResult:
    """读 YAML/JSON 金标 → 跑 analyze → 计算指标。需真实 LLM,手动执行。"""
    import json
    from bidagent.pipeline import analyze
    gold = json.loads(open(gold_path, encoding="utf-8").read())
    report = analyze(files, llm)
    preds = {d.dimension_id: {"found": d.found, "pages": {e.page for e in d.evidence}}
             for d in report.dimensions}
    return compute_metrics(preds, gold)
```

- [ ] **Step 6: 全量测试 + 提交**

Run: `pytest -q`
Expected: 全部通过(预计 ~30+ passed)

```bash
git add src/bidagent/eval tests/test_eval/ src/bidagent/eval/gold_runner.py
git commit -m "feat(eval): gold-set metrics (recall/precision/page-accuracy) + runner"
```

---

## Task 22: 反馈编排(apply_feedback)+ CLI 反馈子命令

**Files:**
- Modify: `src/bidagent/pipeline.py`(追加 `apply_feedback`)
- Modify: `src/bidagent/cli.py`(改 subparsers,加 feedback)
- Test: `tests/test_pipeline_feedback.py`

> **人工审查 gate 在此落地**:`apply_feedback` 只负责"提炼候选规律"并打印,**不直接写库**。人工审查通过 → 调 `save_approved_dimension`(关系库,确定性规则);不通过 → 调 `ExperienceStore.add_experience`(向量库,软经验)。

- [ ] **Step 1: 写失败测试**

```python
# tests/test_pipeline_feedback.py
from bidagent.pipeline import apply_feedback
from bidagent.llm.client import FakeLLMClient
from bidagent.models import Feedback, CandidatePattern

def test_apply_feedback_returns_candidate_patterns():
    llm = FakeLLMClient()
    llm.extract_handler = lambda prompt, rm, tier: rm(patterns=[
        CandidatePattern(dimension_name="履约保证金", find_hints=["履约保证金"],
                         locate_in=["合同条款"], reason="常漏")])
    fb = Feedback(doc_id="d", missed_dimensions=["履约保证金漏了"], wrong_dimensions=[], raw="")
    out = apply_feedback(fb, llm)
    assert len(out) == 1 and out[0].dimension_name == "履约保证金"
    assert llm.extract_calls[0][2] == "tier3"
```

- [ ] **Step 2: 跑测试验证失败**

Run: `pytest tests/test_pipeline_feedback.py -q`
Expected: FAIL(`cannot import name 'apply_feedback'`)

- [ ] **Step 3: 在 pipeline.py 追加 apply_feedback**

顶部 import 区追加:
```python
from bidagent.memory.feedback_store import extract_candidate_patterns
from bidagent.models import Feedback, CandidatePattern
```
文件末尾追加:
```python
def apply_feedback(feedback: Feedback, llm: LLMClient) -> list[CandidatePattern]:
    """流程2:记录反馈 → LLM 提炼候选规律。返回候选规律交人工审查,本函数不直接写库。

    人工审查 gate(由人决定):
      通过   → save_approved_dimension(DimensionSpec(...), db, approved_by)
      不通过 → ExperienceStore.add_experience(reason, {...})
    """
    return extract_candidate_patterns(feedback, llm)
```

- [ ] **Step 4: 跑测试验证通过**

Run: `pytest tests/test_pipeline_feedback.py -q`
Expected: `1 passed`

- [ ] **Step 5: 改 cli.py 为 subparsers 并加 feedback 子命令**

完整替换 `src/bidagent/cli.py`:
```python
# src/bidagent/cli.py
import argparse
import json
import sys
from bidagent.config import API_BASE, API_KEY, DB_PATH, MODEL_MAP
from bidagent.llm.client import OpenAICompatibleClient

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bidagent", description="标书分析智能体")
    sub = p.add_subparsers(dest="mode", required=True)

    pa = sub.add_parser("analyze", help="分析标书")
    pa.add_argument("files", nargs="+", help="标书文件路径(PDF/Word/Excel)")
    pa.add_argument("--ocr", action="store_true")
    pa.add_argument("--db", default=DB_PATH)

    pf = sub.add_parser("feedback", help="处理用户反馈,提炼候选规律(交人工审查)")
    pf.add_argument("--doc", required=True)
    pf.add_argument("--missed", nargs="*")
    pf.add_argument("--wrong", nargs="*")
    pf.add_argument("--raw", default="")
    pf.add_argument("--db", default=DB_PATH)
    return p

def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if not API_KEY:
        print("错误: 未配置 BIDAGENT_API_KEY 环境变量。", file=sys.stderr)
        return 2

    llm = OpenAICompatibleClient(MODEL_MAP, API_BASE, API_KEY)
    if args.mode == "analyze":
        from bidagent.pipeline import analyze
        from bidagent.report.renderer import render_report
        report = analyze(args.files, llm, enable_ocr=args.ocr, db_path=args.db)
        print(render_report(report))
        return 0
    if args.mode == "feedback":
        from bidagent.pipeline import apply_feedback
        from bidagent.models import Feedback
        fb = Feedback(doc_id=args.doc, missed_dimensions=args.missed or [],
                      wrong_dimensions=args.wrong or [], raw=args.raw)
        patterns = apply_feedback(fb, llm)
        for p in patterns:
            print(json.dumps({"dimension_name": p.dimension_name, "find_hints": p.find_hints,
                              "locate_in": p.locate_in, "reason": p.reason}, ensure_ascii=False))
        print("\n以上为候选规律,请人工审查。通过 → save_approved_dimension;不通过 → add_experience。",
              file=sys.stderr)
        return 0
    return 2

if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 6: 更新 Task 20 的 cli 测试以匹配 subparsers**

`tests/test_cli.py` 内命令行改为带 `analyze` 子命令:
```python
[sys.executable, "-m", "bidagent.cli", "analyze", tender_pdf, "--db", str(tmp_path/"t.db")]
```

Run: `pytest tests/test_cli.py tests/test_pipeline_feedback.py -q`
Expected: `2 passed`

- [ ] **Step 7: 提交**

```bash
git add src/bidagent/pipeline.py src/bidagent/cli.py tests/test_pipeline_feedback.py tests/test_cli.py
git commit -m "feat(feedback): apply_feedback orchestration + cli subcommands"
```

---

## Step 1 完成标准(Definition of Done)

- [ ] `pytest -q` 全绿(所有 Task 测试通过)
- [ ] `bidagent <file>` 能输出带页码溯源的维度报告(需配置 `BIDAGENT_API_KEY`)
- [ ] 6 大技术问题中 Step 1 范围全覆盖(见下表)
- [ ] 维度库可被反馈扩展(经人工审查 → SQLite)

### Step 1 对 spec 的覆盖

| spec 技术问题 | 覆盖任务 |
|---|---|
| 问题1 准确度+不漏标(self-reflection 反向查漏/高recall/评测集) | Task 14(reduce 高recall)、15(critic 反查)、21(评测) |
| 问题2 表格解析 | Task 5/7/8(PDF/docx/xlsx 表)、6(表格检测) |
| 问题3 全面读(map-reduce) | Task 12(路由)、13(map)、14(reduce) |
| 问题4 输出按维度格式 | Task 2(模型)、13(结构化提取)、16(渲染) |
| 问题5 隐藏要求 | **Step 2** 计划(本计划不含,已显式标注) |
| 问题6 资质审查 | **Step 3** 计划(本计划不含) |
| 记忆/自进化(人工 gate) | Task 11(SQLite 硬规则)、17(提炼)、18(向量软经验)、22(apply_feedback 编排 + CLI);人工审查 gate = `save_approved_dimension` 由人调用 |

### 显式留到后续计划(避免范围蔓延)
- **问题5 隐藏应标要求**:法规库 + 经验库 RAG + grounded 推断 → Step 2 计划
- **问题6 资质审查**:企业材料结构化 + 匹配判定 + 两层打分 → Step 3 计划
- Tier1 LLM 路由器(当前为确定性关键字路由 seam)、aggressive 反向查漏开关、跨文档冲突归并细化 → Step 1 后续迭代
