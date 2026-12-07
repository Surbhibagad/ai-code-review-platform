export type SupportedLanguage = "python" | "java" | "cpp";

export type SeverityLevel = "critical" | "high" | "medium" | "low" | "info";

export interface ApiErrorPayload {
  error_code: string;
  message: string;
  details: Array<Record<string, unknown>>;
  timestamp: string;
}

export interface HealthResponse {
  status: "healthy";
  app_name: string;
  version: string;
  environment: string;
  timestamp: string;
  checks: {
    api: "ok";
    database: "ok" | "unavailable";
    ai_mode: "disabled" | "configured_unverified";
    sandbox_mode: "disabled" | "configured_unverified";
  };
}

export interface AIStatusResponse {
  enabled: boolean;
  provider: string;
  configured_model: string;
  base_url: string;
  reachable: boolean;
  model_available: boolean;
  available_models: string[];
  detail: string;
}

export interface AnalysisFinding {
  source_tool: string;
  category: string;
  severity: SeverityLevel;
  line_number: number | null;
  column_number: number | null;
  end_line_number: number | null;
  rule_id: string | null;
  message: string;
  suggestion: string | null;
  is_deterministic: boolean;
}

export interface FunctionComplexity {
  name: string;
  line_number: number;
  end_line_number: number;
  cyclomatic_complexity: number;
  complexity_rank: string;
  max_loop_depth: number;
  has_recursion: boolean;
  recursive_call_count: number;
  estimated_time_complexity: string;
  estimated_space_complexity: string;
  is_heuristic: boolean;
  assumptions: string[];
  inefficient_patterns: string[];
}

export interface ComplexitySummary {
  total_functions: number;
  max_cyclomatic_complexity: number;
  average_cyclomatic_complexity: number;
  maintainability_index: number | null;
  functions: FunctionComplexity[];
  disclaimer: string;
}

export interface ToolExecutionStatus {
  tool_name: string;
  available: boolean;
  executed: boolean;
  findings_count: number;
  note: string | null;
}

export interface CodeAnalysisResponse {
  analysis_id: string;
  language: SupportedLanguage;
  filename: string;
  syntax_valid: boolean;
  code_hash: string;
  line_count: number;
  total_findings: number;
  severity_counts: Record<string, number>;
  findings: AnalysisFinding[];
  complexity: ComplexitySummary;
  tools: ToolExecutionStatus[];
  limitations: string[];
  analyzed_at: string;
}

export interface AISuggestionItem {
  title: string;
  severity: "high" | "medium" | "low" | "info";
  category: string;
  line_number: number | null;
  explanation: string;
  why_it_matters: string;
  suggested_fix: string | null;
  is_deterministic: boolean;
  verification_status: "unverified_suggestion";
}

export interface AIReviewFeedback {
  summary: string;
  potential_bugs: AISuggestionItem[];
  improvements: AISuggestionItem[];
  edge_cases: string[];
  disclaimer: string;
}

export interface GeneratedTestPreview {
  id: string;
  test_code: string;
  validation_status: string;
  execution_report: SandboxExecutionReport | null;
  created_at: string;
}

export interface ReviewSummaryItem {
  review_id: string;
  submission_id: string;
  filename: string;
  language: string;
  project_name: string | null;
  status: string;
  syntax_valid: boolean;
  ai_used: boolean;
  ai_model: string | null;
  total_findings: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  info_count: number;
  highest_severity: string;
  created_at: string;
}

export interface ReviewHistoryResponse {
  items: ReviewSummaryItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ReviewDetailResponse {
  review_id: string;
  submission_id: string;
  filename: string;
  language: string;
  project_name: string | null;
  source_code: string;
  code_hash: string;
  line_count: number;
  byte_size: number;
  status: string;
  syntax_valid: boolean;
  ai_used: boolean;
  ai_model: string | null;
  ai_summary: string | null;
  ai_feedback: AIReviewFeedback | null;
  ai_notice: string | null;
  total_findings: number;
  severity_counts: Record<string, number>;
  findings: AnalysisFinding[];
  complexity: ComplexitySummary;
  tools: ToolExecutionStatus[];
  limitations: string[];
  generated_tests: GeneratedTestPreview[];
  created_at: string;
  updated_at: string;
}

export interface DashboardMetricsResponse {
  total_reviews: number;
  total_submissions: number;
  total_issues: number;
  critical_findings: number;
  high_findings: number;
  medium_findings: number;
  low_findings: number;
  info_findings: number;
  language_breakdown: Record<string, number>;
  recent_reviews: ReviewSummaryItem[];
  daily_trends: Array<{
    date: string;
    review_count: number;
    issue_count: number;
  }>;
}

export interface StackFrame {
  filename: string;
  line_number: number;
  function_name: string;
  code_line: string | null;
}

export interface DebugExplainResponse {
  session_id: string;
  language: SupportedLanguage;
  error_type: string;
  error_message: string;
  frames: StackFrame[];
  origin_line: number | null;
  origin_context: string | null;
  explanation: string;
  likely_root_cause: string;
  suggested_fixes: string[];
  corrected_code: string | null;
  change_explanation: string | null;
  ai_used: boolean;
  ai_model: string | null;
  ai_notice: string | null;
  is_deterministic: boolean;
  disclaimer: string;
  created_at: string;
}

export interface TestCaseSuggestion {
  name: string;
  category: "normal" | "boundary" | "invalid_input";
  target_function: string;
  description: string;
  sample_input: string;
  expected_behavior: string;
  is_deterministic: boolean;
}

export interface TestGenerateResponse {
  generated_test_id: string;
  submission_id: string;
  language: SupportedLanguage;
  filename: string;
  detected_functions: string[];
  suggested_cases: TestCaseSuggestion[];
  pytest_code: string;
  syntax_valid: boolean;
  ai_used: boolean;
  ai_model: string | null;
  ai_notice: string | null;
  validation_status: string;
  created_at: string;
}

export interface SandboxExecutionReport {
  sandbox_enabled: boolean;
  docker_available: boolean;
  executed: boolean;
  timed_out: boolean;
  exit_code: number | null;
  passed_count: number;
  failed_count: number;
  error_count: number;
  stdout: string | null;
  stderr: string | null;
  security_controls: string[];
  notice: string | null;
}

export interface TestValidateResponse {
  generated_test_id: string | null;
  source_syntax_valid: boolean;
  test_syntax_valid: boolean;
  test_structure_valid: boolean;
  discovered_test_functions: string[];
  validation_errors: string[];
  validation_status:
    | "passed"
    | "failed"
    | "timeout"
    | "syntax_valid"
    | "syntax_error"
    | "invalid_structure";
  execution_report: SandboxExecutionReport;
  validated_at: string;
}
