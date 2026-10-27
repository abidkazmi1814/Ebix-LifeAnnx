import type {
  AIJob,
  AITask,
  AuditEvent,
  AuditVerify,
  BIReview,
  CaseDetail,
  CaseEvent,
  CaseSummary,
  CheckRun,
  DeadLetter,
  ImportResult,
  Me,
  ReadinessRun,
  Requirement,
  ReviewQueueItem,
  RuleSet,
  RuleSetDetail,
  SubmitResult,
  Task,
} from "./types";

export const API_BASE = "/api/v1";

/** Error raised for any non-2xx response, carrying the backend's {error: {code, message, details}}. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Fetch = typeof fetch;
const TERMINAL_JOB = new Set(["succeeded", "fallback", "failed"]);

export class ApiClient {
  constructor(
    private readonly token: string,
    private readonly fetchImpl: Fetch = (...args) => fetch(...args),
    private readonly base = API_BASE,
  ) {}

  async request<T>(method: string, path: string, body?: unknown, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = { Authorization: `Bearer ${this.token}`, Accept: "application/json" };
    let payload: BodyInit | undefined;
    if (body instanceof FormData) {
      payload = body;
    } else if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }
    const res = await this.fetchImpl(`${this.base}${path}`, { method, headers, body: payload, ...init });
    if (!res.ok) throw await toError(res);
    if (res.status === 204) return undefined as T;
    const type = res.headers.get("content-type") ?? "";
    return (type.includes("application/json") ? res.json() : res.text()) as Promise<T>;
  }

  get = <T>(path: string) => this.request<T>("GET", path);
  post = <T>(path: string, body?: unknown) => this.request<T>("POST", path, body ?? {});

  // identity
  me = () => this.get<Me>("/me");

  // cases
  listCases = (q?: string) => this.get<CaseSummary[]>(`/cases${q ? `?q=${encodeURIComponent(q)}` : ""}`);
  getCase = (id: string) => this.get<CaseDetail>(`/cases/${id}`);
  updateCase = (id: string, appData: Record<string, unknown>) =>
    this.request<CaseDetail>("PATCH", `/cases/${id}`, { app_data: appData });
  timeline = (id: string) => this.get<CaseEvent[]>(`/cases/${id}/timeline`);
  requirements = (id: string) => this.get<Requirement[]>(`/cases/${id}/requirements`);
  tasks = (id: string) => this.get<Task[]>(`/cases/${id}/tasks`);
  updateTask = (caseId: string, taskId: string, status: Task["status"]) =>
    this.request<Task>("PATCH", `/cases/${caseId}/tasks/${taskId}`, { status });
  tasksFromFindings = (caseId: string, runId?: string) =>
    this.post<{ created: Task[]; skipped_existing: string[] }>(`/cases/${caseId}/tasks/from-findings`, {
      run_id: runId ?? null,
    });
  submitCase = (caseId: string, overrideReason?: string) =>
    this.post<SubmitResult>(`/cases/${caseId}/submit`, { override_reason: overrideReason || null });

  // rules
  runReadiness = (caseId: string) => this.post<ReadinessRun>(`/cases/${caseId}/readiness-checks`);
  latestReadiness = async (caseId: string): Promise<ReadinessRun | null> => {
    try {
      return await this.get<ReadinessRun>(`/cases/${caseId}/readiness-checks/latest`);
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) return null;
      throw e;
    }
  };
  ruleSets = () => this.get<RuleSet[]>("/rule-sets");
  ruleSet = (id: string) => this.get<RuleSetDetail>(`/rule-sets/${id}`);
  activateRuleSet = (id: string) => this.post<RuleSet>(`/rule-sets/${id}/activate`);

  // best-interest review
  caseReview = async (caseId: string): Promise<BIReview | null> => {
    try {
      return await this.get<BIReview>(`/cases/${caseId}/bi-review`);
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) return null;
      throw e;
    }
  };
  startReview = (caseId: string) => this.post<BIReview>(`/cases/${caseId}/bi-review`);
  reviewQueue = (status?: string) => this.get<ReviewQueueItem[]>(`/bi-reviews${status ? `?status=${status}` : ""}`);
  getReview = (id: string) => this.get<BIReview>(`/bi-reviews/${id}`);
  updateReview = (id: string, body: Partial<BIReview>) => this.request<BIReview>("PUT", `/bi-reviews/${id}`, body);
  checkReview = (id: string) => this.post<CheckRun>(`/bi-reviews/${id}/check`);
  submitReview = (id: string) => this.post<BIReview>(`/bi-reviews/${id}/submit`);
  decideReview = (id: string, action: "approve" | "return" | "close", reason?: string, overrideReason?: string) =>
    this.post<BIReview>(`/bi-reviews/${id}/decision`, {
      action,
      reason: reason || null,
      override_reason: overrideReason || null,
    });
  evidencePackHtml = (id: string) => this.get<string>(`/bi-reviews/${id}/evidence-pack?format=html`);

  // AI
  createAIJob = (task: AITask, caseId: string, subjectId?: string) =>
    this.post<{ job_id: string; status: string }>("/ai/jobs", { task, case_id: caseId, subject_id: subjectId });
  getJob = (id: string) => this.get<AIJob>(`/jobs/${id}`);
  caseJobs = (caseId: string) => this.get<AIJob[]>(`/cases/${caseId}/ai-jobs`);
  acceptJob = (id: string) => this.post<AIJob>(`/jobs/${id}/accept`);
  dismissJob = (id: string, reason: string) => this.post<AIJob>(`/jobs/${id}/dismiss`, { reason });

  /** Poll an AI job until it reaches a terminal state. */
  async waitForJob(id: string, { intervalMs = 500, timeoutMs = 120_000 } = {}): Promise<AIJob> {
    const deadline = Date.now() + timeoutMs;
    for (;;) {
      const job = await this.getJob(id);
      if (TERMINAL_JOB.has(job.status)) return job;
      if (Date.now() > deadline) throw new ApiError(408, "timeout", "AI job did not finish in time");
      await new Promise((r) => setTimeout(r, intervalMs));
    }
  }

  async runAI(task: AITask, caseId: string, subjectId?: string): Promise<AIJob> {
    const { job_id } = await this.createAIJob(task, caseId, subjectId);
    return this.waitForJob(job_id);
  }

  // audit
  auditEvents = (limit = 200) => this.get<AuditEvent[]>(`/audit?limit=${limit}`);
  verifyAudit = () => this.get<AuditVerify>("/audit/verify");
  auditCsv = () => this.get<string>("/audit/export.csv");

  // integrations
  importStatusCsv = (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return this.request<ImportResult>("POST", "/integrations/status-events/import", form);
  };
  deadLetters = () => this.get<DeadLetter[]>("/integrations/dead-letters");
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
