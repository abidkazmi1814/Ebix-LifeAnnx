import { useState } from "react";
import type { AIJob } from "../api/types";
import { Badge, ErrorBanner, formatDate } from "./ui";

export const MIN_DISMISS_REASON = 5;

const TASK_TITLE: Record<string, string> = {
  nigo_explain: "Explanation of findings",
  agent_message: "Draft message to agent",
  bi_quality_review: "Documentation quality review",
};

interface Props {
  job: AIJob;
  onAccept: (job: AIJob) => Promise<void>;
  onDismiss: (job: AIJob, reason: string) => Promise<void>;
  canDispose?: boolean;
}

/** Shows one AI output. A person must accept it or dismiss it with a reason; it never acts on its own. */
export function AIOutputCard({ job, onAccept, onDismiss, canDispose = true }: Props) {
  const [dismissing, setDismissing] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const result = job.result;
  const isAI = result?.ai_generated ?? false;
  const reasonOk = reason.trim().length >= MIN_DISMISS_REASON;

  async function act(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      setDismissing(false);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }

  if (job.status === "queued" || job.status === "running") {
    return (
      <div className="ai-card" data-testid="ai-output-card" aria-busy="true">
        <div className="ai-label">AI assist</div>
        <p className="muted">Working… ({job.status})</p>
      </div>
    );
  }
  if (job.status === "failed" || !result) {
    return (
      <div className="ai-card" data-testid="ai-output-card">
        <div className="ai-label">AI assist</div>
        <p className="muted">This request failed: {job.errors.join("; ") || "unknown error"}</p>
      </div>
    );
  }

  return (
    <article className={`ai-card ${isAI ? "" : "ai-card-fallback"}`} data-testid="ai-output-card">
      <header className="ai-card-head">
        <div>
          <div className="ai-label" data-testid="ai-label">
            {isAI ? "AI-generated" : "Rule-based fallback"}
          </div>
          <h3>{TASK_TITLE[job.task] ?? job.task}</h3>
        </div>
        {job.disposition && (
          <Badge tone={job.disposition === "accepted" ? "success" : "neutral"} testId="ai-disposition">
            {job.disposition}
          </Badge>
        )}
      </header>
      <p className="small muted">{result.label}</p>

      {job.task === "nigo_explain" && (
        <>
          <p>{result.summary}</p>
          <ul className="ai-list">
            {result.findings?.map((f) => (
              <li key={f.rule_code}>
                <span className="mono strong">{f.rule_code}</span> {f.explanation}
                <div className="small">
                  <span className="muted">Suggested fix:</span> {f.suggested_fix}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
      {job.task === "agent_message" && (
        <div className="ai-message">
          <div className="strong">{result.subject}</div>
          <pre className="ai-body">{result.body}</pre>
        </div>
      )}
      {job.task === "bi_quality_review" && (
        <>
          <p>
            Documentation quality:{" "}
            <Badge tone={result.quality === "Strong" ? "success" : result.quality === "Adequate" ? "warning" : "danger"}>
              {result.quality}
            </Badge>{" "}
            {result.summary}
          </p>
          {result.gaps && result.gaps.length > 0 && (
            <>
              <h4>Gaps</h4>
              <ul className="ai-list">
                {result.gaps.map((g, i) => (
                  <li key={`${g.check_code}-${i}`}>
                    <span className="mono strong">{g.check_code}</span> {g.description}
                  </li>
                ))}
              </ul>
            </>
          )}
          {result.reviewer_questions && result.reviewer_questions.length > 0 && (
            <>
              <h4>Questions for the advisor</h4>
              <ul className="ai-list">
                {result.reviewer_questions.map((q, i) => (
                  <li key={i}>{q}</li>
                ))}
              </ul>
            </>
          )}
        </>
      )}

      <div className="ai-sources small">
        <span className="muted">Sources:</span>{" "}
        {result.sources.length ? result.sources.map((s) => <code key={s}>{s}</code>) : <span>none</span>}
      </div>
      <div className="ai-meta small muted">
        {job.provider} · {job.model} · {job.template_version} · {job.attempts} attempt{job.attempts === 1 ? "" : "s"}
        {job.latency_ms != null && ` · ${job.latency_ms} ms`} · {formatDate(job.finished_at, true)}
      </div>

      {job.disposition === "dismissed" && job.disposition_reason && (
        <p className="small">
          <span className="muted">Dismissed because:</span> {job.disposition_reason}
        </p>
      )}

      <ErrorBanner error={error} />
      {canDispose && !job.disposition && !dismissing && (
        <div className="row gap">
          <button className="btn btn-primary" disabled={busy} onClick={() => act(() => onAccept(job))}>
            Accept
          </button>
          <button className="btn" disabled={busy} onClick={() => setDismissing(true)}>
            Dismiss…
          </button>
        </div>
      )}
      {canDispose && !job.disposition && dismissing && (
        <div className="dismiss-box">
          <label htmlFor={`dismiss-${job.id}`}>Why are you dismissing this output? (required)</label>
          <textarea
            id={`dismiss-${job.id}`}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={2}
            placeholder="e.g. Explanation misses the carrier's specific form"
          />
          {!reasonOk && (
            <div className="small muted">Enter at least {MIN_DISMISS_REASON} characters.</div>
          )}
          <div className="row gap">
            <button
              className="btn btn-danger"
              disabled={busy || !reasonOk}
              onClick={() => act(() => onDismiss(job, reason.trim()))}
            >
              Confirm dismiss
            </button>
            <button className="btn" disabled={busy} onClick={() => setDismissing(false)}>
              Cancel
            </button>
          </div>
        </div>
      )}
    </article>
  );
}
