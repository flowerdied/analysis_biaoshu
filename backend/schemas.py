"""FastAPI 层的 Pydantic 模型（请求/响应），与 bidagent.models 互补。"""
from typing import Optional, Literal
from pydantic import BaseModel, Field


class AnalysisCreateResponse(BaseModel):
    task_id: str
    status: Literal["queued"] = "queued"


class TaskInfo(BaseModel):
    task_id: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    doc_names: list[str]
    created_at: str = ""
    page_count: int = 0
    dimension_hit: int = 0
    dimension_total: int = 0
    report: Optional[dict] = None
    error: Optional[str] = None
    source_dir: str = ""  # 持久化的源文件目录
    render_pdf: str = ""  # 转换后的 PDF 路径(供截图等使用)


class TaskListResponse(BaseModel):
    tasks: list[TaskInfo]
    total: int
    page: int
    limit: int


class SSEProgressEvent(BaseModel):
    stage: Literal["parsing", "extracting", "reducing", "auditing", "inferring", "experience", "complete"]
    message: str
    percent: float
    dimension: Optional[str] = None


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
    extraction_status: Literal["ok", "llm_unavailable", "no_patterns"] = "ok"


class PatternApproveRequest(BaseModel):
    approved: list[int] = Field(default_factory=list)
    rejected: list[int] = Field(default_factory=list)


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


class SelfAuditTaskInfo(BaseModel):
    task_id: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    enterprise_names: list[str] = Field(default_factory=list)
    created_at: str = ""
    capability_count: int = 0
    fatal_count: int = 0
    satisfied_count: int = 0
    total_score: float = 0.0
    max_score: float = 0.0
    audit_report: Optional[dict] = None
    error: Optional[str] = None


class ExperienceItem(BaseModel):
    id: str
    standard: str
    source: str = ""
    category: str = ""
    tags: list[str] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""

class ExperienceCreate(BaseModel):
    standard: str
    source: str = ""
    category: str = ""
    tags: list[str] = Field(default_factory=list)

class ExperienceUpdate(BaseModel):
    standard: str | None = None
    source: str | None = None
    category: str | None = None
    tags: list[str] | None = None
