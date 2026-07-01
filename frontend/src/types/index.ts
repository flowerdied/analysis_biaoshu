export interface Evidence {
  page: number;
  verbatim_quote: string;
  chunk_id: string;
  section_path?: string;
}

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

export interface HiddenRequirement {
  dimension_id: string;
  dimension_name: string;
  category: string;
  found: boolean;
  value: string;
  suggestion?: string;
  requirement_type: '实质性' | '评分项' | '信息性';
  evidence: Evidence[];
  confidence: number;
  hidden: boolean;
  risk_flag: '废标风险' | '失分风险' | '正常';
}

export interface Conflict {
  dimension_id: string;
  description: string;
  pages: number[];
}

export interface Report {
  doc_id: string;
  dimensions: DimensionFinding[];
  missing_dimensions: string[];
  conflicts: Conflict[];
  hidden_dimensions: HiddenRequirement[];
  experiences_used: string[];
  summary: string;
}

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

export interface TaskListResponse {
  tasks: TaskInfo[];
  total: number;
  page: number;
  limit: number;
}

export interface SSEProgressEvent {
  stage: 'parsing' | 'extracting' | 'reducing' | 'auditing' | 'complete';
  message: string;
  percent: number;
  dimension?: string;
}

export interface AnalysisCreateResponse {
  task_id: string;
  status: 'queued';
}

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

export interface CandidatePattern {
  index: number;
  dimension_name: string;
  find_hints: string[];
  locate_in: string[];
  reason: string;
}

export interface PatternsResponse {
  patterns: CandidatePattern[];
  extraction_status: 'ok' | 'llm_unavailable' | 'no_patterns';
}

export interface PatternApproveRequest {
  approved: number[];
  rejected: number[];
}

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

// ---- Self-Audit (Step 3) ----

export interface AuditMatch {
  requirement_id: string;
  requirement_text: string;
  requirement_type: '实质性' | '评分项' | '信息性';
  matched: boolean;
  level: '满足' | '部分满足' | '不满足' | '不确定';
  gap: string;
  score: number;
  risk_flag: '废标风险' | '失分风险' | '正常';
}

export interface SelfAuditReport {
  tender_doc_id: string;
  enterprise_doc_ids: string[];
  capabilities: Array<{type: string; name: string; detail: string; source_file: string}>;
  matches: AuditMatch[];
  fatal_count: number;
  partial_count: number;
  satisfied_count: number;
  total_score: number;
  max_score: number;
  qa_advice: string;
}

export interface SelfAuditTaskInfo {
  task_id: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  tender_name?: string;
  enterprise_names: string[];
  capability_count: number;
  fatal_count: number;
  satisfied_count: number;
  total_score: number;
  max_score: number;
  audit_report?: SelfAuditReport;
  error?: string;
}

export interface SelfAuditSSEProgressEvent {
  stage: 'parsing' | 'extracting' | 'auditing' | 'complete';
  message: string;
  percent: number;
}

// ---- Experience Knowledge Base ----

export interface ExperienceItem {
  id: string;
  standard: string;
  source: string;
  category: string;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface ExperienceCreate {
  standard: string;
  source?: string;
  category?: string;
  tags?: string[];
}

// ---- Analysis History ----

export interface AnalysisRecord {
  task_id: string;
  doc_names: string[];
  created_at: string;
  status: string;
  dimension_hits: number;
  dimension_total: number;
  hidden_count: number;
  output_dir: string;
  linked_experience_ids: string[];
  linked_standard_ids: string[];
  report_summary: string;
}
