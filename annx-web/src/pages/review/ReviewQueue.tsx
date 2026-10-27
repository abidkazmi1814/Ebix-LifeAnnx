import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { Decision, TxDetail } from "../../api/types";
import { useApi } from "../../auth";
import { money } from "../transactions/common";

/** LA-REV-01: cases waiting at the review stop in the reviewer's business units, oldest first. */
export function ReviewQueue() {
  const api = useApi();
  const queue = useLoad(() => api.reviewQueue(), [api]);
  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Review queue</h1>
          <div className="muted small">Cases routed by suitability score or an AutoFail answer (US-08). Open a case to decide.</div>
        </div>
      </div>
      <Card title={`Waiting (${queue.data?.length ?? 0})`} testId="review-queue">
        <ErrorBanner error={queue.error} />
        {!queue.data?.length ? (
          <Empty>No cases are waiting for review.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table compact">
              <thead>
                <tr>
                  <th>Case</th>
                  <th>Rep</th>
                  <th>Premium</th>
                  <th>Score</th>
                  <th>Why it is here</th>
                  <th>Waiting since</th>
                </tr>
              </thead>
              <tbody>
                {queue.data.map((t) => (
                  <tr key={t.id} data-testid="queue-row">
                    <td>
                      <Link to={`/transactions/${t.id}`} className="strong">
                        {t.owner_name}
                      </Link>
                      <div className="small muted mono">
                        {t.confirmation_number} · {t.carrier_product_code}
                      </div>
                    </td>
                    <td className="small">
                      {t.rep_name}
                      <div className="muted">{t.business_unit_name}</div>
                    </td>
                    <td className="small">{money(t.premium)}</td>
                    <td>{t.suitability_score ?? "—"}</td>
                    <td className="small">
                      {t.review_reasons.map((r) => (
                        <div key={r}>{r}</div>
                      ))}
                      {t.warnings > 0 && <Badge tone="warning">{t.warnings} warning(s)</Badge>}
                    </td>
                    <td className="small">{formatDate(t.submitted_at, true)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

const OUTCOME_TONE: Record<string, string> = { approve: "success", decline: "warning", close: "neutral" };
export const MAX_COMMENT = 8000;

/** On the case page: the reviewer's decision form (LA-REV-04) and every decision so far (LA-REV-06). */
export function ReviewPanel({ tx, onDecided }: { tx: TxDetail; onDecided: () => void }) {
  const api = useApi();
  const decisions = useLoad(() => api.decisions(tx.id), [api, tx.id, tx.status]);
  const action = useAction();
  const [comment, setComment] = useState("");
  const canDecide = tx.actions.includes("decide");
  if (!canDecide && !decisions.data?.length) return null;

  const decide = (outcome: string) =>
    action.run(async () => {
      await api.decide(tx.id, outcome, comment);
      setComment("");
      onDecided();
    });

  return (
    <Card title="Review" testId="review-panel">
      <ErrorBanner error={decisions.error ?? action.error} />
      {canDecide && (
        <div data-testid="decision-form">
          <p className="small muted">You see the case read-only. A decline returns it to the rep with your comment; a close ends it.</p>
          <textarea
            aria-label="Comment"
            rows={4}
            maxLength={MAX_COMMENT}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            style={{ width: "100%" }}
          />
          <div className="row between wrap">
            <span className="small muted" data-testid="comment-count">
              {comment.length.toLocaleString()} / {MAX_COMMENT.toLocaleString()}
            </span>
            <div className="row gap">
              <button className="btn btn-primary" disabled={action.busy} onClick={() => void decide("approve")}>
                Approve
              </button>
              <button className="btn" disabled={action.busy || !comment.trim()} onClick={() => void decide("decline")}>
                Decline
              </button>
              <button className="btn btn-danger" disabled={action.busy || !comment.trim()} onClick={() => void decide("close")}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
      <DecisionList decisions={decisions.data ?? []} />
    </Card>
  );
}

export function DecisionList({ decisions }: { decisions: Decision[] }) {
  if (!decisions.length) return null;
  return (
    <ol className="status-history" data-testid="decisions">
      {decisions.map((d) => (
        <li key={d.id} className="small">
          <Badge tone={OUTCOME_TONE[d.outcome]}>{d.outcome}</Badge> {d.reviewer_name} ·{" "}
          <span className="muted">{formatDate(d.created_at, true)}</span>
          {d.comment && <div style={{ whiteSpace: "pre-wrap" }}>{d.comment}</div>}
        </li>
      ))}
    </ol>
  );
}
