import { useState } from "react";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { AIOutput, TxDetail } from "../../api/types";
import { useApi, useAuth } from "../../auth";

type Task = "nigo_explanation" | "documentation_review";
const ENDPOINT: Record<Task, "nigo-explanation" | "suitability-review"> = {
  nigo_explanation: "nigo-explanation",
  documentation_review: "suitability-review",
};
const TITLE: Record<Task, string> = {
  nigo_explanation: "Explain the validation results (AI)",
  documentation_review: "Suitability documentation review (AI)",
};
const POLL_MS = 1000;
const POLL_LIMIT = 60;

/** AI assistance on the case (LA-AI-01, -02): ask, wait for the job (it is polled, LA-AI-07), read the labelled
 * result, then accept it or dismiss it with a reason (LA-AI-06). AI never changes any result. */
export function AIPanel({
  tx,
  task,
  canRequest,
  onChanged,
}: {
  tx: TxDetail;
  task: Task;
  canRequest: boolean;
  onChanged?: () => void;
}) {
  const api = useApi();
  const outputs = useLoad(() => api.aiOutputs(tx.id), [api, tx.id]);
  const action = useAction();
  const mine = (outputs.data ?? []).filter((o) => o.task === task);
  const latest = mine[0];
  if (!canRequest && !latest) return null;

  const ask = () =>
    action.run(async () => {
      let out = await api.requestAI(tx.id, ENDPOINT[task]);
      for (let i = 0; out.status === "queued" && i < POLL_LIMIT; i++) {
        await new Promise((r) => setTimeout(r, POLL_MS));
        out = await api.aiOutput(out.id);
      }
      await outputs.reload();
      onChanged?.();
    });

  return (
    <Card
      title={TITLE[task]}
      testId={`ai-${task}`}
      actions={
        canRequest && (
          <button className="btn btn-small btn-ai" disabled={action.busy} onClick={() => void ask()}>
            {action.busy ? "Working…" : latest ? "Ask again" : "Ask AI"}
          </button>
        )
      }
    >
      <ErrorBanner error={outputs.error ?? action.error} />
      {latest ? (
        <AIOutputView
          out={latest}
          onChanged={() => {
            void outputs.reload();
            onChanged?.();
          }}
        />
      ) : (
        <Empty>
          {task === "nigo_explanation"
            ? "Ask for a plain-language fix list for every error and warning, with a draft note to the client."
            : "Ask for a quality rating, documentation gaps and questions to put to the rep. It gives no verdict."}
        </Empty>
      )}
      {mine.length > 1 && <div className="small muted">{mine.length - 1} earlier answer(s) kept.</div>}
    </Card>
  );
}

export function AIOutputView({ out, onChanged }: { out: AIOutput; onChanged: () => void }) {
  const api = useApi();
  const { can } = useAuth();
  const action = useAction();
  const [reason, setReason] = useState("");
  const o = out.output;
  if (out.status === "queued") return <p className="small muted">Working on it…</p>;
  if (out.status === "failed") return <div className="banner banner-danger">The AI job failed: {out.errors.join("; ")}</div>;

  const dispose = (kind: "accept" | "dismiss") =>
    action.run(async () => {
      await api.disposeAI(out.id, kind, reason);
      setReason("");
      onChanged();
    });

  return (
    <div data-testid="ai-output">
      <div className="ai-label" data-testid="ai-label">
        <Badge tone={out.ai_generated ? "info" : "neutral"}>{out.ai_generated ? "AI-generated" : "Rule-based"}</Badge>{" "}
        <span className="small muted">{out.label}</span>
      </div>
      <div className="small muted">
        {out.provider}
        {out.model && ` · ${out.model}`} · {out.prompt_version} · asked by {out.requested_by_name} ·{" "}
        {formatDate(out.created_at, true)}
      </div>
      <p>{o.summary}</p>
      {out.task === "nigo_explanation" ? (
        <>
          <ul className="plain" data-testid="ai-items">
            {(o.items ?? []).map((i: { code: string; owner: string; explanation: string; fix: string }) => (
              <li key={i.code} className="small">
                <span className="mono strong">{i.code}</span> <Badge tone="neutral">{i.owner}</Badge> {i.explanation}
                <div>→ {i.fix}</div>
              </li>
            ))}
          </ul>
          <h4>Draft note to the client</h4>
          <pre className="small" style={{ whiteSpace: "pre-wrap" }} data-testid="client-note">
            {o.client_note}
          </pre>
        </>
      ) : (
        <>
          <div>
            Documentation quality: <strong data-testid="quality">{o.quality}</strong>
          </div>
          <h4>Gaps</h4>
          <ul className="plain small" data-testid="ai-gaps">
            {(o.gaps ?? []).map((g: { code: string; description: string }) => (
              <li key={g.code}>
                <span className="mono strong">{g.code}</span> {g.description}
              </li>
            ))}
            {!o.gaps?.length && <li className="muted">None.</li>}
          </ul>
          <h4>Questions for the rep</h4>
          <ul className="plain small">
            {(o.reviewer_questions ?? []).map((q: string) => (
              <li key={q}>• {q}</li>
            ))}
          </ul>
        </>
      )}
      <div className="small muted">Sources: {(o.sources ?? []).join(", ")}</div>
      {out.disposition ? (
        <div className="banner banner-info small" data-testid="disposition">
          {out.disposition === "accepted" ? "Accepted" : "Dismissed"} by {out.disposed_by_name}
          {out.disposition_reason && `: ${out.disposition_reason}`}
        </div>
      ) : (
        can("ai.dispose") && (
          <div className="row gap wrap action-bar" data-testid="dispose">
            <button className="btn btn-small btn-primary" disabled={action.busy} onClick={() => void dispose("accept")}>
              Accept
            </button>
            <input aria-label="Reason for dismissing" placeholder="Reason for dismissing" value={reason} onChange={(e) => setReason(e.target.value)} />
            <button className="btn btn-small" disabled={action.busy || reason.trim().length < 3} onClick={() => void dispose("dismiss")}>
              Dismiss
            </button>
          </div>
        )
      )}
      <ErrorBanner error={action.error} />
    </div>
  );
}
