// Shapes returned by the LifeAnnx API (/api/v1). Kept in sync with the backend Pydantic schemas by hand.

export type Role = "advisor" | "case_manager" | "reviewer" | "admin";
export type Severity = "blocker" | "warning" | "info";

export interface Me {
  tenant_id: string;
  tenant_name: string;
  user_id: string;
  name: string;
  role: Role;
  permissions: string[];
}

export interface CaseSummary {
  id: string;
  case_number: string;
  partner_ref: string | null;
  product_type: string;
  product_line: "life" | "annuity";
  product_name: string;
  carrier_name: string;
  status: string;
  carrier_status: string | null;
  advisor_user_id: string;
  advisor_name: string;
  client_name: string;
  open_requirements: number;
  overdue_requirements: number;
  open_tasks: number;
  updated_at: string;
}

export interface CaseDetail extends CaseSummary {
  app_data: Record<string, unknown>;
  data_version: number;
  submitted_at: string | null;
  submitted_by: string | null;
  submit_override_reason: string | null;
  created_at: string;
}

export interface CaseEvent {
  id: string;
  type: string;
  source: "user" | "rules" | "ai" | "import" | "system";
  summary: string;
  detail: Record<string, unknown>;
  actor_id: string | null;
  occurred_at: string;
}

export interface Requirement {
  id: string;
  code: string;
  description: string;
  status: "open" | "received" | "waived";
  source: string;
  opened_at: string;
  sla_days: number;
  due_at: string;
  received_at: string | null;
  overdue: boolean;
  days_open: number;
}

export interface Task {
  id: string;
  case_id: string;
  title: string;
  detail: string;
  source: string;
  rule_code: string | null;
  rule_version: number | null;
  field: string | null;
  severity: string | null;
  owner_role: string;
  assignee_user_id: string | null;
  status: "open" | "done" | "cancelled";
  created_at: string;
  completed_at: string | null;
}

export interface Finding {
  rule_code: string;
  rule_version: number;
  rule_set_id: string;
  severity: Severity;
  field: string;
  message: string;
  fix: string;
  owner: string;
}

export interface ReadinessRun {
  id: string;
  case_id: string;
  data_version: number;
  engine_version: string;
  input_hash: string;
  rule_sets: { id: string; name: string; version: number }[];
  score: number;
  blockers: number;
  warnings: number;
  findings: Finding[];
  passed: string[];
  not_applicable: string[];
  trigger: string;
  created_at: string;
  is_current: boolean;
}

export interface SubmitResult {
  case_id: string;
  status: string;
  submitted_at: string;
  readiness_run_id: string;
  score: number;
  open_blockers: string[];
  overridden: boolean;
}

export type AITask = "nigo_explain" | "agent_message" | "bi_quality_review";

export interface AIJob {
  id: string;
  task: AITask;
  subject_type: string;
  subject_id: string;
  case_id: string;
  status: "queued" | "running" | "succeeded" | "fallback" | "failed";
  provider: string | null;
  model: string | null;
  template_version: string | null;
  attempts: number;
  latency_ms: number | null;
  input_fields: string[];
  result: AIResult | null;
  errors: string[];
  requested_by: string;
  created_at: string;
  finished_at: string | null;
  disposition: "accepted" | "dismissed" | null;
  disposition_reason: string | null;
  disposed_by: string | null;
  disposed_at: string | null;
}

export interface AIResult {
  generated_by: "ai" | "rules_fallback";
  ai_generated: boolean;
  label: string;
  sources: string[];
  // nigo_explain
  summary?: string;
  findings?: { rule_code: string; explanation: string; suggested_fix: string }[];
  // agent_message
  subject?: string;
  body?: string;
  covered_rule_codes?: string[];
  // bi_quality_review
  quality?: "Strong" | "Adequate" | "Weak";
  gaps?: { check_code: string; description: string }[];
  reviewer_questions?: string[];
}

export interface CheckResult {
  code: string;
  title: string;
  severity: "blocker" | "warning";
  passed: boolean;
  message: string;
  field: string;
}

export interface CheckRun {
  checks_version: string;
  data_version: number;
  checked_at: string;
  results: CheckResult[];
  open_blockers: string[];
  open_warnings: string[];
}

export interface Alternative {
  description: string;
  reason_not_selected: string;
}

export interface BIReview {
  id: string;
  case_id: string;
  status: "draft" | "submitted" | "approved" | "returned" | "closed";
  consumer_profile: Record<string, string | number | null>;
  recommendation: Record<string, unknown>;
  rationale: string;
  alternatives: Alternative[];
  disclosures: Record<string, boolean>;
  replacement: Record<string, unknown>;
  data_version: number;
  check_results: Partial<CheckRun>;
  submitted_at: string | null;
  decided_by: string | null;
  decided_at: string | null;
  decision_reason: string | null;
  override_reason: string | null;
}

export interface ReviewQueueItem {
  id: string;
  case_id: string;
  case_number: string;
  advisor_name: string;
  product_name: string;
  status: string;
  submitted_at: string | null;
  open_blockers: number;
}

export interface RuleSet {
  id: string;
  name: string;
  version: number;
  description: string;
  status: "draft" | "active" | "retired";
  created_by: string;
  created_at: string;
  activated_by: string | null;
  activated_at: string | null;
  rule_count: number;
}

export interface Rule {
  code: string;
  severity: Severity;
  field: string;
  applies_to: string[];
  when: unknown;
  logic: unknown;
  message: string;
  fix: string;
  owner: string;
}

export interface RuleSetDetail extends RuleSet {
  rules: Rule[];
}

export interface AuditEvent {
  seq: number;
  created_at: string;
  actor_kind: string;
  actor_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  payload: Record<string, unknown>;
  prev_hash: string;
  hash: string;
}

export interface AuditVerify {
  ok: boolean;
  events_checked: number;
  first_bad_seq: number | null;
  reason: string | null;
}

export interface DeadLetter {
  id: string;
  batch_id: string;
  row_number: number;
  raw: Record<string, string>;
  error: string;
  resolved: boolean;
  created_at: string;
}

export interface ImportResult {
  batch_id: string;
  filename: string;
  rows_total: number;
  applied: number;
  duplicates: number;
  dead_lettered: number;
  dead_letters: DeadLetter[];
}
