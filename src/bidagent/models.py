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
    section_path: str = ""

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
    hidden_dimensions: list[DimensionFinding] = Field(default_factory=list)
    experiences_used: list[str] = Field(default_factory=list)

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


class RegulationTrigger(BaseModel):
    dimension_id: str | None = None           # None=不限维度,有值=仅该维度触发
    keywords: list[str] = Field(default_factory=list)
    condition: Literal["any", "all"] = "any"  # any=命中任一keyword即触发; all=全部命中才触发


class RegulationRule(BaseModel):
    id: str                                   # R1, R2, ...
    law: str                                  # 法律/法规名称
    article: str                              # 条款号
    trigger: RegulationTrigger = Field(default_factory=RegulationTrigger)
    implied_requirement: str                  # 隐含的应标要求
    suggestion: str = ""                      # 建议应对措施
    requirement_type: Literal["实质性", "评分项", "信息性"] = "实质性"
    grade: Literal["法律强制", "行政法规", "行业惯例", "风险提示"] = "法律强制"


class EnterpriseCapability(BaseModel):
    """企业自身能力条目(从企业资质文件中提取)。"""
    type: Literal["资质", "人员", "业绩", "财务", "其他"]
    name: str                                    # 资质名称/人员岗位/业绩项目名
    detail: str = ""                             # 具体信息:等级/数量/金额/时间
    source_file: str = ""                        # 来源文件路径
    chunk_id: str = ""                           # 来源 chunk_id
    valid_until: str | None = None               # 有效期(资质/证书)


class AuditMatch(BaseModel):
    """标书一条要求 vs 企业能力的匹配结果。"""
    requirement_id: str                          # 对应标书维度 id(D1/D2/…)
    requirement_text: str                        # 标书要求摘要
    requirement_type: Literal["实质性", "评分项", "信息性"]
    matched: bool                                # 是否有匹配的企业能力
    level: Literal["满足", "部分满足", "不满足", "不确定"] = "不确定"
    matched_capability: EnterpriseCapability | None = None  # 最佳匹配的企业能力
    gap: str = ""                                # 差距描述(不满足/部分满足时)
    score: float = 0.0                           # 满足度评分(0~1;实质性=0或1)
    risk_flag: Literal["废标风险", "失分风险", "正常"] = "正常"


class AuditReport(BaseModel):
    """自资质审查报告。"""
    tender_doc_id: str                           # 对应标书 id
    enterprise_doc_ids: list[str] = Field(default_factory=list)
    capabilities: list[EnterpriseCapability] = Field(default_factory=list)
    matches: list[AuditMatch] = Field(default_factory=list)
    # 打分汇总
    fatal_count: int = 0                         # 实质性不满足项数(任一=废标)
    partial_count: int = 0                       # 部分满足项数
    satisfied_count: int = 0                     # 完全满足项数
    total_score: float = 0.0                     # 评分项加权总分
    max_score: float = 0.0                       # 评分项满分
    qa_advice: str = ""                          # LLM 生成的答疑建议(追加到末尾)


class ExperienceStandard(BaseModel):
    """经验知识库条目:标准格式为'当……,应……'。"""
    id: str = ""
    standard: str = ""                         # 经验知识(格式:当……,应……)
    source: str = ""                           # 来源依据(法条/案例/经验)
    category: str = ""                         # 分类(资质/商务/技术/法律/风险)
    tags: list[str] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


class AnalysisRecord(BaseModel):
    """分析历史记录:关联每次分析与其产出的经验/标准。"""
    task_id: str                        # 分析任务 id
    doc_names: list[str] = Field(default_factory=list)
    created_at: str = ""
    status: str = "completed"           # completed / failed
    dimension_hits: int = 0            # 命中维度数
    dimension_total: int = 0           # 总维度数
    hidden_count: int = 0              # 隐藏要求数
    output_dir: str = ""               # 产物目录
    linked_experience_ids: list[str] = Field(default_factory=list)   # 关联经验 ID
    linked_standard_ids: list[str] = Field(default_factory=list)     # 关联标准 ID
    report_summary: str = ""           # 报告摘要
