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

class PatternList(BaseModel):
    patterns: list[CandidatePattern] = Field(default_factory=list)
