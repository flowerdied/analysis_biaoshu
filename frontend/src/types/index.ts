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
