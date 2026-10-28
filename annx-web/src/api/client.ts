import { ApiError } from "@lifeannx/api/client";
import type {
  ActionInfo,
  AnnxMe,
  Completeness,
  LifeCaseCreated,
  LifeDashboard,
  LifeProduct,
  LifeProductFields,
  PlatformMe,
  PlatformOverview,
  SubmissionAttempt,
  BusinessUnit,
  ConfigChange,
  Activation,
  DistributorProfile,
  EffectiveView,
  Health,
  ProductProfile,
  ProductProfileDetail,
  ProfileMessage,
  ProfileMessageDetail,
  Question,
  QuestionGroup,
  QuestionInput,
  Restriction,
  RestrictionCatalog,
  RestrictionInput,
  RestrictionSummary,
  ReviewStop,
  RoleInfo,
  Selection,
  Shelf,
  ShelfState,
  SuitabilityConfig,
  SuitabilityResult,
  SobQuery,
  TxDetail,
  TxEvent,
  TxQuestion,
  TxSummary,
  TxAttachments,
  AppNotification,
  AIOutput,
  AuditEvent,
  AuditQuery,
  ChainCheck,
  InboundFile,
  OutboundFile,
  Dashboard,
  Decision,
  QueueItem,
  SubmitResult,
  ValidationState,
  UserCreated,
  UserInfo,
} from "./types";

export { ApiError };
export type { AnnxMe, Health };
export const ANNX_API_BASE = "/api/annx/v1";

type Fetch = typeof fetch;

/** Annx API client. Errors use the LifeAnnx ApiError so LifeAnnx UI components render them unchanged. */
export class AnnxClient {
  constructor(
    private readonly token: string,
    private readonly fetchImpl: Fetch = (...args) => fetch(...args),
    private readonly base = ANNX_API_BASE,
    /** Called when the server says the session or key is no longer valid (expired, signed out elsewhere). */
    private readonly onUnauthorized?: () => void,
  ) {}

  request<T>(method: string, path: string, body?: unknown): Promise<T> {
    return this.requestWith<T>(method, path, body, {});
  }

  async requestWith<T>(method: string, path: string, body: unknown, extra: Record<string, string>): Promise<T> {
    const headers: Record<string, string> = { Authorization: `Bearer ${this.token}`, Accept: "application/json", ...extra };
    let payload: BodyInit | undefined;
    if (body instanceof FormData) payload = body;
    else if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }
    const res = await this.fetchImpl(`${this.base}${path}`, { method, headers, body: payload });
    if (res.status === 401) this.onUnauthorized?.();
    if (!res.ok) throw await toError(res);
    if (res.status === 204) return undefined as T;
    const type = res.headers.get("content-type") ?? "";
    return (type.includes("application/json") ? res.json() : res.text()) as Promise<T>;
  }

  get = <T>(path: string) => this.request<T>("GET", path);
  post = <T>(path: string, body?: unknown) => this.request<T>("POST", path, body ?? {});

  // identity
  me = () => this.get<AnnxMe>("/me");
  platformMe = () => this.get<PlatformMe>("/platform/me");
  lifeDashboard = () => this.get<LifeDashboard>("/platform/life-dashboard");
  platformOverview = () => this.get<PlatformOverview>("/platform/overview");
  lifeProducts = (includeRetired = false) =>
    this.get<LifeProduct[]>(`/platform/life-products${includeRetired ? "?include_retired=true" : ""}`);
  createLifeProduct = (body: LifeProductFields & { code: string }) =>
    this.post<LifeProduct>("/platform/life-products", body);
  reviseLifeProduct = (code: string, body: LifeProductFields) =>
    this.request<LifeProduct>("PUT", `/platform/life-products/${encodeURIComponent(code)}`, body);
  retireLifeProduct = (code: string) =>
    this.post<LifeProduct>(`/platform/life-products/${encodeURIComponent(code)}/retire`);
  lifeAdvisors = () => this.get<{ id: string; name: string }[]>("/platform/life-advisors");
  createLifeCase = (body: { product_code: string; advisor_user_id?: string }, idempotencyKey: string) =>
    this.requestWith<LifeCaseCreated>("POST", "/platform/life-cases", body, { "Idempotency-Key": idempotencyKey });
  saveLifeSection = (caseId: string, section: string, value: unknown, expectedVersion: number) =>
    this.request<{ data_version: number; app_data: Record<string, unknown> }>(
      "PUT", `/platform/life-cases/${caseId}/sections/${section}`, { value, expected_version: expectedVersion });

  // organization
  actions = () => this.get<ActionInfo[]>("/actions");
  businessUnits = () => this.get<BusinessUnit[]>("/business-units");
  createBusinessUnit = (body: { name: string; code: string; parent_id: string }) =>
    this.post<BusinessUnit>("/business-units", body);
  updateBusinessUnit = (id: string, body: { name?: string; parent_id?: string }) =>
    this.request<BusinessUnit>("PATCH", `/business-units/${id}`, body);
  roles = () => this.get<RoleInfo[]>("/roles");
  createRole = (body: { name: string; description: string; actions: string[] }) => this.post<RoleInfo>("/roles", body);
  updateRole = (id: string, body: { description?: string; actions?: string[] }) =>
    this.request<RoleInfo>("PUT", `/roles/${id}`, body);
  users = () => this.get<UserInfo[]>("/users");
  createUser = (body: { name: string; email: string; persona: string; home_unit_id: string | null }) =>
    this.post<UserCreated>("/users", body);
  assignRole = (userId: string, roleId: string, unitId: string | null) =>
    this.post<UserInfo>(`/users/${userId}/roles`, { role_id: roleId, business_unit_id: unitId });
  removeAssignment = (userId: string, assignmentId: string) =>
    this.request<void>("DELETE", `/users/${userId}/roles/${assignmentId}`);

  // carrier product onboarding
  profileMessages = () => this.get<ProfileMessage[]>("/profile-messages");
  profileMessage = (id: string) => this.get<ProfileMessageDetail>(`/profile-messages/${id}`);
  uploadProfileMessage = (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return this.request<ProfileMessageDetail>("POST", "/profile-messages", form);
  };
  productProfiles = (environment?: string) =>
    this.get<ProductProfile[]>(`/product-profiles${environment ? `?environment=${environment}` : ""}`);
  productProfile = (id: string) => this.get<ProductProfileDetail>(`/product-profiles/${id}`);
  activateProduct = (id: string, activationDate?: string) =>
    this.post<ProductProfileDetail>(`/product-profiles/${id}/activate`, { activation_date: activationDate || null });
  retireProduct = (id: string) => this.post<ProductProfileDetail>(`/product-profiles/${id}/retire`);
  promoteProduct = (id: string) => this.post<ProductProfileDetail>(`/product-profiles/${id}/promote`);
  distributorProfiles = (environment?: string) =>
    this.get<DistributorProfile[]>(`/distributor-profiles${environment ? `?environment=${environment}` : ""}`);
  activateDistributorProfile = (id: string) => this.post<DistributorProfile>(`/distributor-profiles/${id}/activate`);
  deactivateDistributorProfile = (id: string) =>
    this.post<DistributorProfile>(`/distributor-profiles/${id}/deactivate`);

  // distributor shelf and product selection
  shelf = (environment: string) => this.get<Shelf>(`/shelf?${query({ environment })}`);
  setActivation = (carrier: string, product: string, body: ShelfChange) =>
    this.request<Activation>("PUT", `/shelf/products/${carrier}/${product}/activation`, body);
  setAutoActivate = (environment: string, autoActivate: boolean) =>
    this.request<unknown>("PUT", "/shelf/settings", { environment, auto_activate: autoActivate });
  shelfHistory = (params: { environment?: string; carrier?: string; product?: string }) =>
    this.get<Activation[]>(`/shelf/history?${query(params)}`);
  productSelection = (params: SelectionQuery) => this.get<Selection>(`/product-selection?${query(params)}`);

  // restrictions
  restrictionCatalog = () => this.get<RestrictionCatalog>("/restrictions/catalog");
  restrictions = (on?: string) => this.get<RestrictionSummary[]>(`/restrictions?${query({ on })}`);
  createRestriction = (body: RestrictionInput) => this.post<Restriction>("/restrictions", body);
  changeRestriction = (seriesId: string, body: RestrictionChange) =>
    this.request<Restriction>("PUT", `/restrictions/${seriesId}`, body);
  endRestriction = (seriesId: string, body: { effective_date: string; note: string }) =>
    this.post<Restriction>(`/restrictions/${seriesId}/end`, body);
  restrictionHistory = (seriesId: string) => this.get<Restriction[]>(`/restrictions/${seriesId}/history`);
  effectiveRestrictions = (params: { carrier?: string; product?: string; on?: string }) =>
    this.get<EffectiveView>(`/restrictions/effective?${query(params)}`);
  exportRestrictions = () => this.get<string>("/restrictions/export");

  // suitability questions and review stop
  suitabilityConfig = () => this.get<SuitabilityConfig>("/suitability/config");
  createQuestionGroup = (body: { code: string; name: string; threshold: number | null; note?: string }) =>
    this.post<QuestionGroup>("/question-groups", body);
  updateQuestionGroup = (id: string, body: Record<string, unknown>) =>
    this.request<QuestionGroup>("PATCH", `/question-groups/${id}`, body);
  createQuestion = (body: QuestionInput) => this.post<Question>("/questions", body);
  updateQuestion = (id: string, body: Partial<QuestionInput> & { active?: boolean }) =>
    this.request<Question>("PATCH", `/questions/${id}`, body);
  createReviewStop = (body: { code: string; name: string; description: string }) =>
    this.post<ReviewStop>("/review-stops", body);
  updateReviewStop = (id: string, body: { name?: string; description?: string; active?: boolean }) =>
    this.request<ReviewStop>("PATCH", `/review-stops/${id}`, body);
  suitabilityHistory = (entityId?: string) =>
    this.get<ConfigChange[]>(`/suitability/history?${query({ entity_id: entityId })}`);
  evaluateSuitability = (body: { facts: Record<string, unknown>; answers: Record<string, string | string[]> }) =>
    this.post<SuitabilityResult>("/suitability/evaluate", body);

  // transactions and Status of Business
  transactions = (f: SobQuery = {}) => {
    const q = new URLSearchParams(
      query({ rep: f.rep, from: f.from, to: f.to, q: f.q, sort: f.sort, order: f.order, rejected: f.rejected ? "true" : undefined }),
    );
    for (const s of f.status ?? []) q.append("status", s);
    return this.get<TxSummary[]>(`/transactions?${q.toString()}`);
  };
  createTransaction = (body: { state: string; carrier_code: string; product_code: string }, idempotencyKey?: string) =>
    this.requestWith<TxDetail>("POST", "/transactions", body, idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {});
  transaction = (id: string) => this.get<TxDetail>(`/transactions/${id}`);
  saveSection = (id: string, section: string, value: unknown, expectedVersion?: number) =>
    this.request<TxDetail>("PATCH", `/transactions/${id}`, { section, value, expected_version: expectedVersion ?? null });
  deleteTransaction = (id: string) => this.request<TxSummary>("DELETE", `/transactions/${id}`);
  attempts = (id: string) => this.get<SubmissionAttempt[]>(`/transactions/${id}/attempts`);
  timeline = (id: string) => this.get<TxEvent[]>(`/transactions/${id}/timeline`);
  transactionQuestions = (id: string) =>
    this.get<{ questions: TxQuestion[]; facts: Record<string, unknown> }>(`/transactions/${id}/questions`);
  getSetting = <T,>(key: string) => this.get<{ key: string; value: T | null }>(`/me/settings/${key}`);
  validate = (id: string) => this.post<ValidationState>(`/transactions/${id}/validate`);
  completeness = (id: string) => this.get<Completeness>(`/transactions/${id}/completeness`);
  checkDraft = (id: string, section: string, value: unknown) =>
    this.post<Completeness>(`/transactions/${id}/completeness`, { section, value });
  validationState = (id: string) => this.get<ValidationState>(`/transactions/${id}/validation`);
  attachments = (id: string) => this.get<TxAttachments>(`/transactions/${id}/attachments`);
  addAttachment = (id: string, file: File, requirement?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (requirement) form.append("requirement", requirement);
    return this.request<TxAttachments>("POST", `/transactions/${id}/attachments`, form);
  };
  removeAttachment = (attachmentId: string) => this.request<TxAttachments>("DELETE", `/attachments/${attachmentId}`);
  /** A file the API serves behind the bearer key (documents, attachments), as an object URL to open. */
  fileUrl = async (path: string) => {
    const res = await this.fetchImpl(`${this.base}${path}`, { headers: { Authorization: `Bearer ${this.token}` } });
    if (!res.ok) throw await toError(res);
    return URL.createObjectURL(await res.blob());
  };
  submit = (id: string, idempotencyKey?: string) =>
    this.requestWith<SubmitResult>("POST", `/transactions/${id}/submit`, {}, idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {});
  reviewQueue = () => this.get<QueueItem[]>("/review-queue");
  decide = (id: string, outcome: string, comment: string) =>
    this.post<Decision>(`/transactions/${id}/decisions`, { outcome, comment });
  decisions = (id: string) => this.get<Decision[]>(`/transactions/${id}/decisions`);
  notifications = (unread = false) => this.get<AppNotification[]>(`/notifications${unread ? "?unread=true" : ""}`);
  readNotification = (id: string) => this.post<{ marked: number }>(`/notifications/${id}/read`);
  readAllNotifications = () => this.post<{ marked: number }>("/notifications/read-all");
  dashboard = () => this.get<Dashboard>("/dashboard");
  runTransmission = () => this.post<{ run_id: string | null; files: OutboundFile[]; transmitted: number }>("/transmission/runs");
  outboundFiles = () => this.get<OutboundFile[]>("/transmission/outbound");
  outboundFile = (id: string) => this.get<OutboundFile>(`/transmission/outbound/${id}`);
  sampleReject = (id: string) => this.get<Record<string, unknown>>(`/transmission/outbound/${id}/sample-reject`);
  uploadRejects = (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return this.request<InboundFile>("POST", "/transmission/inbound", form);
  };
  inboundFiles = () => this.get<InboundFile[]>("/transmission/inbound");
  requestAI = (txId: string, task: "nigo-explanation" | "suitability-review") =>
    this.post<AIOutput>(`/transactions/${txId}/ai/${task}`);
  aiOutput = (id: string) => this.get<AIOutput>(`/ai-outputs/${id}`);
  aiOutputs = (txId: string) => this.get<AIOutput[]>(`/transactions/${txId}/ai-outputs`);
  disposeAI = (id: string, action: "accept" | "dismiss", reason = "") =>
    this.post<AIOutput>(`/ai-outputs/${id}/actions`, { action, reason });
  audit = (q: AuditQuery = {}) =>
    this.get<{ total: number; events: AuditEvent[] }>(
      `/audit?${query({ from: q.from, to: q.to, action: q.action, actor: q.actor, limit: String(q.limit ?? 100), offset: String(q.offset ?? 0) })}`,
    );
  verifyAudit = () => this.get<ChainCheck>("/audit/verify");
  exportAudit = (q: AuditQuery = {}) => this.get<string>(`/audit/export?${query({ from: q.from, to: q.to, action: q.action })}`);
  putSetting = <T,>(key: string, value: T) => this.request<{ key: string; value: T }>("PUT", `/me/settings/${key}`, value);
}

export interface ShelfChange {
  environment: string;
  business_unit_id: string | null;
  state: ShelfState;
  note: string;
}

export type SelectionQuery = {
  state: string;
  transaction_type: string;
  environment: string;
  business_unit_id?: string;
};

export interface RestrictionChange {
  name?: string;
  values: Record<string, unknown>;
  effective_date: string;
  note: string;
}

/** Query string from the given parameters, leaving out empty ones. */
export function query(params: Record<string, string | undefined | null>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) q.set(k, v);
  return q.toString();
}

// ---------------------------------------------------------------------------- sign-in (no token yet)

export interface AuthConfig {
  password: boolean;
  sso: boolean;
  sso_provider_name: string;
  idle_minutes: number;
  developer_keys: boolean;
}

export interface NewSession {
  token: string;
  expires_at: string;
  idle_minutes: number;
  method: "password" | "sso";
}

async function publicCall<T>(method: string, path: string, body?: unknown, fetchImpl: Fetch = (...a) => fetch(...a)): Promise<T> {
  const res = await fetchImpl(`${ANNX_API_BASE}${path}`, {
    method,
    headers: { Accept: "application/json", ...(body !== undefined ? { "Content-Type": "application/json" } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw await toError(res);
  return (res.status === 204 ? undefined : res.json()) as Promise<T>;
}

export const authApi = {
  config: () => publicCall<AuthConfig>("GET", "/auth/config"),
  login: (email: string, password: string) => publicCall<NewSession>("POST", "/auth/login", { email, password }),
  forgot: (email: string) => publicCall<{ message: string }>("POST", "/auth/password/forgot", { email }),
  reset: (token: string, newPassword: string) =>
    publicCall<void>("POST", "/auth/password/reset", { token, new_password: newPassword }),
  logout: (token: string) =>
    fetch(`${ANNX_API_BASE}/auth/logout`, { method: "POST", headers: { Authorization: `Bearer ${token}` }, keepalive: true })
      .then(() => undefined)
      .catch(() => undefined), // the browser forgets the token either way
  /** Full-page navigation: the server sends the browser on to the identity provider. */
  ssoStartUrl: `${ANNX_API_BASE}/auth/sso/start`,
};

export async function fetchHealth(fetchImpl: Fetch = (...args) => fetch(...args)): Promise<Health> {
  const res = await fetchImpl("/healthz");
  if (!res.ok) throw await toError(res);
  return res.json();
}

async function toError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    if (body?.error) return new ApiError(res.status, body.error.code, body.error.message, body.error.details ?? {});
    if (Array.isArray(body?.detail)) {
      const msg = body.detail.map((d: { loc?: unknown[]; msg: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`);
      return new ApiError(res.status, "validation_failed", msg.join("; "), { detail: body.detail });
    }
    return new ApiError(res.status, "error", body?.detail ?? res.statusText);
  } catch {
    return new ApiError(res.status, "error", res.statusText || `HTTP ${res.status}`);
  }
}
