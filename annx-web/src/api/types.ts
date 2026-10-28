// Shapes returned by the Annx API (/api/annx/v1), kept in sync with backend/annx schemas by hand.

export type PartnerType = "carrier" | "distributor" | "platform";

export interface Grant {
  action: string;
  business_unit_id: string | null; // null = all business units
}

/** The two businesses of the unified Ebix LifeAnnx platform. */
export type BusinessId = "life" | "annuity";

/** GET /platform/me: who is signed in and which businesses they may open (any user of the platform). */
export interface PlatformMe {
  user_id: string;
  name: string;
  email: string;
  tenant_name: string;
  lifeannx_role: string;
  annx_partner_code: string | null;
  businesses: { id: BusinessId; label: string }[];
}

/** Headline life figures: life cases only; LifeAnnx annuity cases are counted apart as legacy (D-1). */
export interface LifeCounts {
  cases: number;
  by_status: Record<string, number>;
  open_requirements: number;
  overdue_requirements: number;
  cases_with_overdue: number;
  open_tasks: number;
  legacy_annuity_cases: number;
}

export interface LifeCaseBrief {
  id: string;
  case_number: string;
  client_name: string;
  product_name: string;
  product_type: string;
  carrier_name: string;
  status: string;
  advisor_name: string;
  open_requirements: number;
  overdue_requirements: number;
  updated_at: string;
}

/** GET /platform/life-dashboard */
export interface LifeDashboard {
  scope: "all" | "mine";
  counts: LifeCounts;
  recent: LifeCaseBrief[];
  attention: LifeCaseBrief[];
  legacy_annuity: { id: string; case_number: string; product_type: string; product_name: string; status: string }[];
}

/** The organization's life product catalogue (PRD Phase 3). */
export interface LifeProduct {
  id: string;
  code: string;
  version: number;
  name: string;
  carrier_name: string;
  product_type: string;
  illustration_version: string | null;
  status: "active" | "retired";
  retired_at: string | null;
  created_at: string;
}

export interface LifeProductFields {
  name: string;
  carrier_name: string;
  product_type: string;
  illustration_version?: string | null;
}

export interface LifeCaseCreated {
  case_id: string;
  case_number: string;
  product_code: string;
  product_version: number;
  created: boolean;
}

/** GET /platform/overview: one section per business the user has (null otherwise); counts only (D-4). */
export interface PlatformOverview {
  life: ({ available: true } & LifeCounts) | { available: false } | null;
  annuity: {
    available: true;
    transactions?: number;
    by_status?: Record<string, number>;
    review_queue?: number;
    recent_rejects: number;
    awaiting_transmission?: number;
  } | null;
}

export interface AnnxMe {
  tenant_id: string;
  partner_name: string;
  partner_type: PartnerType;
  partner_code: string;
  user_id: string;
  name: string;
  persona: string;
  home_unit_id: string | null;
  home_unit_name: string | null;
  actions: string[];
  grants: Grant[];
}

export interface Health {
  status: string;
  app: string;
  env: string;
  database: string;
  schema_revision: string | null;
}

export interface ActionInfo {
  code: string;
  spec_id: string;
  label: string;
  area: string;
  allowed: boolean;
}

export interface BusinessUnit {
  id: string;
  name: string;
  code: string;
  parent_id: string | null;
  depth: number;
  path: string;
}

export interface RoleInfo {
  id: string;
  name: string;
  description: string;
  actions: string[];
  assignments: number;
}

export interface Assignment {
  id: string;
  role_id: string;
  role_name: string;
  business_unit_id: string | null;
  business_unit_name: string;
}

export interface UserInfo {
  id: string;
  name: string;
  email: string;
  persona: string;
  home_unit_id: string | null;
  home_unit_name: string | null;
  active: boolean;
  assignments: Assignment[];
}

export interface UserCreated extends UserInfo {
  api_key: string;
}

// ---------------------------------------------------------------- products (increment 2)

export type ProfileStatus =
  | "new"
  | "validation_in_process"
  | "valid"
  | "invalid"
  | "deploying"
  | "ready"
  | "scheduled"
  | "active"
  | "inactive";

export interface FieldError {
  field: string;
  message: string;
}

export interface HistoryEntry {
  from_status: string | null;
  to_status: string;
  actor_id: string | null;
  note: string;
  created_at: string;
}

export interface ProfileRef {
  id: string;
  code: string;
  version: string;
  status: ProfileStatus;
  distributor_partner_code: string;
}

export interface DistributorProfile {
  id: string;
  environment: string;
  code: string;
  version: string;
  name: string;
  distributor_partner_code: string;
  status: ProfileStatus;
  validation_errors: FieldError[];
  activated_at: string | null;
  promoted_from_id: string | null;
  linked_products: number;
}

export interface ProductProfile {
  id: string;
  environment: string;
  carrier_product_code: string;
  version: string;
  name: string;
  product_type: string;
  status: ProfileStatus;
  validation_errors: FieldError[];
  scheduled_activation: string | null;
  activated_at: string | null;
  promoted_from_id: string | null;
  message_id: string | null;
  distributor_profiles: ProfileRef[];
  blocking_profiles: ProfileRef[];
}

export interface CarrierRule {
  code: string;
  severity: "blocker" | "warning";
  field: string;
  message: string;
  logic: unknown;
}

export interface ProductDefinition {
  states_available: string[];
  issue_age: { min: number; max: number };
  premium: { min: number; max: number };
  surrender_period_years: number;
  riders: string[];
  allocations: { code: string; name: string }[];
  rules: CarrierRule[];
}

export interface ProductProfileDetail extends ProductProfile {
  definition: ProductDefinition;
  history: HistoryEntry[];
}

export interface ProfileMessage {
  id: string;
  filename: string;
  environment: string | null;
  status: "new" | "in_process" | "accepted" | "failed";
  sha256: string;
  uploaded_by: string;
  errors: FieldError[];
  summary: { distributor_profiles?: number; product_profiles?: number; valid?: number; invalid?: number };
  created_at: string;
}

export interface ProfileMessageDetail extends ProfileMessage {
  history: HistoryEntry[];
  distributor_profiles: DistributorProfile[];
  product_profiles: ProductProfile[];
}

// distributor shelf and restrictions (increment 3)
export type ShelfState = "on" | "off" | "inherit";

export interface Activation {
  id: string;
  environment: string;
  carrier_code: string;
  carrier_product_code: string;
  business_unit_id: string | null;
  business_unit_name: string | null;
  state: ShelfState;
  mode: "manual" | "automatic";
  approved_by: string | null;
  approved_by_name: string;
  approved_at: string;
  note: string;
}

export interface ShelfEntry {
  carrier_code: string;
  carrier_name: string;
  carrier_product_code: string;
  name: string;
  product_type: string;
  version: string | null;
  carrier_available: boolean;
  firm_state: "on" | "off";
  firm: Activation | null;
  units: Activation[];
}

export interface Shelf {
  environment: string;
  auto_activate: boolean;
  products: ShelfEntry[];
}

export interface SelectionCandidate {
  carrier_code: string;
  carrier_name: string;
  carrier_product_code: string;
  version: string;
  name: string;
  product_type: string;
  offered: boolean;
  reasons: string[];
}

export interface Selection {
  environment: string;
  state: string;
  transaction_type: string;
  business_unit_id: string;
  business_unit_name: string;
  on: string;
  products: SelectionCandidate[];
}

export interface Restriction {
  id: string;
  series_id: string;
  version: number;
  name: string;
  level: string;
  restriction_type: string;
  target_carrier_code: string | null;
  target_product_code: string | null;
  values: Record<string, unknown>;
  effective_date: string;
  ended: boolean;
  note: string;
  created_by: string | null;
  created_by_name: string;
  created_at: string;
}

export interface RestrictionSummary extends Restriction {
  status: "in_force" | "scheduled" | "change_scheduled" | "ended";
  in_force_version: number | null;
  versions: number;
}

export interface RestrictionInput {
  name: string;
  level: string;
  restriction_type: string;
  target_carrier_code: string | null;
  target_product_code: string | null;
  values: Record<string, unknown>;
  effective_date: string;
  note: string;
}

export interface EffectiveRule {
  restriction_type: string;
  party: string | null;
  value: Record<string, unknown>;
  conflict: string | null;
  sources: Restriction[];
}

export interface EffectiveView {
  carrier_code: string | null;
  carrier_product_code: string | null;
  on: string;
  rules: EffectiveRule[];
}

export interface RestrictionCatalog {
  levels: string[];
  types: string[];
  transaction_types: string[];
  owner_types: string[];
  plan_types: string[];
  payment_methods: string[];
}

// suitability (increment 4)
export interface AnswerOption {
  code: string;
  label: string;
  score: number;
  flag: "none" | "auto_fail" | "warning";
}

export interface Question {
  id: string;
  group_id: string;
  code: string;
  text: string;
  help_text: string;
  kind: "single_choice" | "multi_choice";
  options: AnswerOption[];
  required: boolean;
  display_condition: Record<string, unknown> | null;
  required_condition: Record<string, unknown> | null;
  position: number;
  active: boolean;
  version: number;
}

export interface QuestionGroup {
  id: string;
  code: string;
  name: string;
  threshold: number | null;
  position: number;
  active: boolean;
  version: number;
  questions: Question[];
}

export interface ReviewStop {
  id: string;
  code: string;
  name: string;
  description: string;
  active: boolean;
  version: number;
}

export interface SuitabilityConfig {
  groups: QuestionGroup[];
  review_stops: ReviewStop[];
  facts: Record<string, string>;
  rules: Record<string, string>;
}

export interface QuestionInput {
  group_id: string;
  code?: string;
  text: string;
  help_text: string;
  kind: "single_choice" | "multi_choice";
  options: AnswerOption[];
  required: boolean;
  display_condition: Record<string, unknown> | null;
  required_condition: Record<string, unknown> | null;
  note?: string;
}

export interface ConfigChange {
  entity_type: string;
  entity_id: string;
  version: number;
  action: string;
  snapshot: Record<string, unknown>;
  changed_by: string | null;
  changed_by_name: string;
  note: string;
  created_at: string;
}

export interface SuitabilityResult {
  score: number;
  groups: { code: string; name: string; score: number; threshold: number | null; routes: boolean }[];
  auto_fail: { question_code: string; question: string; answer: string; flag: string }[];
  warnings: { question_code: string; question: string; answer: string; flag: string }[];
  errors: { question_code: string; message: string }[];
  shown: string[];
  review_required: boolean;
  review_stop: ReviewStop | null;
  reasons: string[];
}

// transactions and Status of Business (increment 5)
export interface TxSummary {
  id: string;
  status: string;
  transaction_type: string;
  environment: string;
  state: string;
  carrier_code: string;
  carrier_product_code: string;
  product_name: string;
  product_type: string;
  product_version: string;
  owner_name: string;
  premium: number | null;
  confirmation_number: string | null;
  rep_user_id: string;
  rep_name: string;
  business_unit_id: string;
  business_unit_name: string;
  last_section: string;
  data_version: number;
  created_at: string;
  updated_at: string;
  submitted_at: string | null;
  returned: boolean;
  transmitted_at: string | null;
  rejected_at: string | null;
  reject_code: string | null;
  reject_reason: string | null;
  actions: string[];
}

/** GET /transactions/{id}/attempts (PRD gap assessment BR-07). */
export interface SubmissionAttempt {
  kind: "submit" | "transmission" | "carrier_reject" | string;
  outcome: string;
  reference: string | null;
  detail: string | null;
  correlation_id: string | null;
  actor_name: string;
  created_at: string;
}

export interface TxDetail extends TxSummary {
  updated_by_name?: string | null;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: Record<string, any>;
  sections: { id: string; label: string; saved: boolean }[];
  product: {
    riders: string[];
    allocations: { code: string; name: string }[];
    issue_age: { min: number; max: number } | null;
    premium: { min: number; max: number } | null;
  };
}

export interface TxEvent {
  kind: string;
  detail: Record<string, unknown>;
  actor_id: string | null;
  actor_name: string;
  created_at: string;
}

export interface TxQuestion {
  code: string;
  group: string;
  text: string;
  help_text: string;
  kind: "single_choice" | "multi_choice";
  options: AnswerOption[];
  shown: boolean;
  required: boolean;
}

export interface SobQuery {
  status?: string[];
  rep?: string;
  from?: string;
  to?: string;
  q?: string;
  sort?: string;
  order?: "asc" | "desc";
  rejected?: boolean;
}

// validation, documents and attachments (increment 6)
export interface Finding {
  code: string;
  source: "application" | "carrier_profile" | "firm_restriction" | "suitability";
  field: string;
  section: string;
  message: string;
}

/** GET/POST /transactions/{id}/completeness: what Validate waits for (user decision 2026-10-28). */
export interface Completeness {
  complete: boolean;
  required: string[]; // field paths that must be entered
  missing: Finding[]; // required entries not there yet
  invalid: Finding[]; // entries of an unsaved draft that are not valid (code FORMAT)
}

export interface ValidationRun {
  id: string;
  data_version: number;
  passed: boolean;
  errors: Finding[];
  warnings: Finding[];
  suitability_score: number;
  review_required: boolean;
  review: {
    stop: { id: string; name: string } | null;
    reasons: string[];
    groups: { code: string; name: string; score: number; threshold: number | null; routes: boolean }[];
    skipped_carrier_rules: string[];
  };
  rule_versions: Record<string, unknown>;
  facts_hash: string;
  validated_on: string;
  created_at: string;
  actor_name: string;
}

export interface TxDocument {
  id: string;
  kind: string;
  label: string;
  filename: string;
  data_version: number;
  size: number;
  sha256: string;
  created_at: string;
  current: boolean;
}

export interface ValidationState {
  latest: ValidationRun | null;
  can_submit: boolean;
  submit_blocked_because: string;
  documents: TxDocument[];
}

export interface TxAttachments {
  requirements: { code: string; label: string; reason: string; complete: boolean }[];
  attachments: {
    id: string;
    requirement: string | null;
    filename: string;
    content_type: string;
    size: number;
    sha256: string;
    uploaded_by_name: string;
    created_at: string;
  }[];
  can_change: boolean;
}

// submission, review, notifications, dashboard (increment 7)
export interface SubmitResult {
  id: string;
  status: string;
  confirmation_number: string;
  next_step: string;
  review_stop: string | null;
}

export interface QueueItem extends TxSummary {
  suitability_score: number | null;
  review_reasons: string[];
  warnings: number;
}

export interface Decision {
  id: string;
  outcome: "approve" | "decline" | "close";
  comment: string;
  reviewer_id: string;
  reviewer_name: string;
  created_at: string;
}

export interface AppNotification {
  id: string;
  channel: "email" | "alert";
  kind: string;
  subject: string;
  body: string;
  recipient_email: string;
  transaction_id: string | null;
  read: boolean;
  created_at: string;
}

export interface Dashboard {
  status_counts?: Record<string, number>;
  my_pending?: number;
  returned_to_me?: { id: string; confirmation_number: string | null; owner_name: string }[];
  review_queue?: { count: number; oldest_submitted_at: string | null };
  products_awaiting_activation?: string[];
  carrier_scheduled_products?: string[];
  recent_rejects: RejectSummary[];
  awaiting_transmission?: number;
  unread_notifications: number;
}

// simulated transmission (increment 8)
export interface OutboundFile {
  id: string;
  run_id: string;
  filename: string;
  carrier_code: string;
  distributor_code: string;
  record_count: number;
  sha256: string;
  path: string;
  created_at: string;
  content?: string;
}

export interface InboundFile {
  id: string;
  filename: string;
  sha256: string;
  status: "processed" | "failed";
  matched: number;
  problems: { record: number | null; message: string }[];
  created_at: string;
}

export interface RejectSummary {
  id: string;
  confirmation_number: string | null;
  owner_name: string;
  reject_code: string | null;
  reject_reason: string | null;
  rejected_at: string;
}

// AI assistance (increment 9)
export interface AIOutput {
  id: string;
  transaction_id: string;
  task: "nigo_explanation" | "documentation_review";
  status: "queued" | "succeeded" | "fallback" | "failed";
  generated_by: "ai" | "rules_fallback" | null;
  ai_generated: boolean;
  label: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  output: Record<string, any>;
  provider: string;
  model: string;
  prompt_version: string;
  input_sha256: string;
  attempts: number;
  errors: string[];
  requested_by_name: string;
  created_at: string;
  disposition: "accepted" | "dismissed" | null;
  disposition_reason: string;
  disposed_by_name: string;
  disposed_at: string | null;
}

// audit (increment 10)
export interface AuditEvent {
  seq: number;
  created_at: string;
  actor_kind: string;
  actor_id: string | null;
  actor_name: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  payload: Record<string, unknown>;
  prev_hash: string;
  hash: string;
}

export interface AuditQuery {
  from?: string;
  to?: string;
  action?: string;
  actor?: string;
  limit?: number;
  offset?: number;
}

export interface ChainCheck {
  ok: boolean;
  events_checked: number;
  first_bad_seq: number | null;
  reason: string | null;
}
