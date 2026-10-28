import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Card, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { TxDetail } from "../../api/types";
import { useApi, useAuth } from "../../auth";
import { ReviewPanel } from "../review/ReviewQueue";
import { AIPanel } from "./AIPanel";
import { AttachmentsPanel, ValidationPanel } from "./ValidationPanel";
import { SectionForm } from "./WizardSections";
import { TxStatusBadge, money } from "./common";

/** The application wizard (FR-04). Each section is saved on its own, so progress is kept up to the last screen
 * (LA-TXN-08). A transaction the user may not edit opens read-only. */
export function Wizard() {
  const { id = "" } = useParams();
  const api = useApi();
  const { can } = useAuth();
  const navigate = useNavigate();
  const tx = useLoad(() => api.transaction(id), [api, id]);
  const [section, setSection] = useState<string | null>(null);
  const [tick, setTick] = useState(0); // refreshes the timeline after validation or attachment changes
  // Unsaved edits in the open section (PRD gap assessment FR-009, EC-04): asked about before moving on.
  const [unsaved, setUnsaved] = useState<unknown | null>(null);
  const [leavingTo, setLeavingTo] = useState<string | null>(null);
  const action = useAction();
  const t = tx.data;

  useEffect(() => {
    if (t && section === null) setSection(t.last_section);
  }, [t, section]);

  useEffect(() => {
    if (unsaved === null) return; // refresh, close or typed address: the browser asks before leaving
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [unsaved]);

  if (!t) return <Card title="Application">{tx.error ? <ErrorBanner error={tx.error} /> : <p>Loading…</p>}</Card>;
  const editable = t.actions.includes("edit");
  const index = t.sections.findIndex((s) => s.id === section);
  const current = t.sections[index] ?? t.sections[0];

  const save = (value: unknown, next: boolean) =>
    action.run(async () => {
      const saved = await api.saveSection(t.id, current.id, value, t.data_version);
      tx.setData(saved);
      setUnsaved(null);
      if (next && index < t.sections.length - 1) setSection(t.sections[index + 1].id);
    });

  const goTo = (target: string) => {
    if (target === current.id) return;
    if (unsaved !== null && editable) setLeavingTo(target);
    else setSection(target);
  };
  const leave = (target: string) => {
    setUnsaved(null);
    setLeavingTo(null);
    setSection(target);
  };
  const saveAndLeave = (target: string) =>
    action.run(async () => {
      tx.setData(await api.saveSection(t.id, current.id, unsaved, t.data_version));
      leave(target);
    });

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>{t.owner_name || "New application"}</h1>
          <div className="muted small">
            {t.carrier_product_code} {t.product_name} v{t.product_version} · {t.state} · {t.transaction_type.replace("_", " ")} ·{" "}
            {t.business_unit_name} · {t.rep_name}
          </div>
        </div>
        <div className="row gap">
          <TxStatusBadge status={t.status} />
          <Link className="btn btn-small" to="/transactions">
            Status of Business
          </Link>
          {t.actions.includes("delete") && (
            <button
              className="btn btn-small btn-danger"
              disabled={action.busy}
              onClick={() =>
                window.confirm("Delete this pending application? It is kept as Deleted in the history.") &&
                void action.run(async () => {
                  await api.deleteTransaction(t.id);
                  navigate("/transactions");
                })
              }
            >
              Delete
            </button>
          )}
        </div>
      </div>
      <StatusBanner tx={t} />
      {!editable && t.status === "pending" && (
        <div className="banner banner-info" data-testid="read-only">
          Read-only: you cannot edit transactions in this business unit.
        </div>
      )}
      <ErrorBanner error={action.error} />
      <div className="wizard">
        <nav className="wizard-steps" aria-label="Sections">
          <ol>
            {t.sections.map((s, i) => (
              <li key={s.id}>
                <button
                  className={`wizard-step ${s.id === current.id ? "active" : ""}`}
                  disabled={action.busy} // finish saving first: the next save carries the new version
                  aria-current={s.id === current.id ? "step" : undefined}
                  onClick={() => goTo(s.id)}
                >
                  <span className="wizard-num">{s.saved ? "✓" : i + 1}</span> {s.label}
                </button>
              </li>
            ))}
          </ol>
          <dl className="facts small">
            <div>
              <dt>Premium</dt>
              <dd>{money(t.premium)}</dd>
            </div>
            <div>
              <dt>Saved</dt>
              <dd>{formatDate(t.updated_at, true)}</dd>
            </div>
            {t.updated_by_name && (
              <div>
                <dt>Last change by</dt>
                <dd data-testid="updated-by">{t.updated_by_name}</dd>
              </div>
            )}
            <div>
              <dt>Version</dt>
              <dd className="mono" data-testid="data-version">
                {t.data_version}
              </dd>
            </div>
          </dl>
        </nav>
        <Card title={current.label} testId="wizard-section">
          {leavingTo && (
            <div className="banner banner-warning row gap wrap" role="alertdialog" aria-label="Unsaved changes"
                 data-testid="unsaved-guard">
              <span>
                You have unsaved changes in {current.label}. Save them before moving to{" "}
                {t.sections.find((s) => s.id === leavingTo)?.label ?? "the next section"}?
              </span>
              <button className="btn btn-small btn-primary" disabled={action.busy}
                      onClick={() => void saveAndLeave(leavingTo)}>
                Save and go
              </button>
              <button className="btn btn-small" disabled={action.busy} onClick={() => leave(leavingTo)}>
                Discard changes
              </button>
              <button className="btn btn-small" disabled={action.busy} onClick={() => setLeavingTo(null)}>
                Stay here
              </button>
            </div>
          )}
          <SectionForm
            key={`${current.id}-${t.data_version}`}
            tx={t as TxDetail}
            section={current.id}
            readOnly={!editable}
            busy={action.busy}
            onSave={(value, next) => void save(value, next)}
            onDraftChange={setUnsaved}
          />
        </Card>
      </div>
      <div className="grid-2">
        <ValidationPanel
          tx={t}
          onGoTo={(s) => goTo(s)}
          onValidated={() => setTick((n) => n + 1)}
          onSubmitted={() => void tx.reload().then(() => setTick((n) => n + 1))}
        />
        <AttachmentsPanel tx={t} onChanged={() => setTick((n) => n + 1)} />
      </div>
      <AIPanel
        tx={t}
        task="nigo_explanation"
        canRequest={t.status === "pending" && can("ai.request")}
        onChanged={() => setTick((n) => n + 1)}
      />
      <AIPanel
        tx={t}
        task="documentation_review"
        canRequest={t.status === "under_review" && can("review.queue") && can("ai.request")}
        onChanged={() => setTick((n) => n + 1)}
      />
      <ReviewPanel tx={t} onDecided={() => void tx.reload().then(() => setTick((n) => n + 1))} />
      <Attempts id={t.id} version={t.data_version + tick * 100000} />
      <Timeline id={t.id} version={t.data_version + tick * 100000} />
    </div>
  );
}

const ATTEMPT_LABEL: Record<string, string> = {
  submit: "Submission",
  transmission: "Transmission",
  carrier_reject: "Carrier response",
};

/** Each submission and transmission attempt with its outcome and support reference (PRD gap assessment BR-07). */
function Attempts({ id, version }: { id: string; version: number }) {
  const api = useApi();
  const rows = useLoad(() => api.attempts(id), [api, id, version]);
  if (!rows.data?.length) return null;
  return (
    <Card title="Submission attempts" testId="attempts">
      <table className="table compact">
        <thead>
          <tr>
            <th>When</th>
            <th>Step</th>
            <th>Outcome</th>
            <th>Reference</th>
            <th>By</th>
            <th>Support reference</th>
          </tr>
        </thead>
        <tbody>
          {rows.data.map((a, i) => (
            <tr key={i}>
              <td className="small">{formatDate(a.created_at, true)}</td>
              <td>{ATTEMPT_LABEL[a.kind] ?? a.kind}</td>
              <td>
                {a.outcome.replace(/_/g, " ")}
                {a.detail && <div className="small muted">{a.detail}</div>}
              </td>
              <td className="mono small">{a.reference ?? "—"}</td>
              <td className="small">{a.actor_name}</td>
              <td className="mono small" title="Quote this when contacting support">
                {a.correlation_id ?? "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function Timeline({ id, version }: { id: string; version: number }) {
  const api = useApi();
  const events = useLoad(() => api.timeline(id), [api, id, version]);
  return (
    <Card title="Timeline" testId="timeline">
      <ol className="status-history">
        {(events.data ?? []).map((e, i) => (
          <li key={i} className="small">
            <span className="muted">{formatDate(e.created_at, true)}</span> · {e.actor_name} · {e.kind}
            {e.detail.section ? ` ${String(e.detail.section)}` : ""}
          </li>
        ))}
      </ol>
    </Card>
  );
}

/** Where the case stands after submission (PD-01), or why it came back. */
export function StatusBanner({ tx }: { tx: TxDetail }) {
  const n = tx.confirmation_number;
  if (tx.status === "under_review")
    return (
      <div className="banner banner-warning" data-testid="status-banner">
        Submitted · confirmation number <strong className="mono">{n}</strong> · waiting at the review stop.
      </div>
    );
  if (tx.status === "transmitted" && tx.rejected_at)
    return (
      <div className="banner banner-danger" data-testid="status-banner">
        Rejected by carrier · <strong className="mono">{n}</strong> · {tx.reject_code}: {tx.reject_reason}. The case stays
        Transmitted; how it is corrected is not defined yet (G-13).
      </div>
    );
  if (tx.status === "transmitted")
    return (
      <div className="banner banner-success" data-testid="status-banner">
        Transmitted to the carrier · <strong className="mono">{n}</strong>
        {tx.transmitted_at && <> · {new Date(tx.transmitted_at).toLocaleString()}</>}.
      </div>
    );
  if (tx.status === "submitted")
    return (
      <div className="banner banner-success" data-testid="status-banner">
        Submitted · confirmation number <strong className="mono">{n}</strong> · awaiting transmission to the carrier.
      </div>
    );
  if (tx.status === "closed")
    return (
      <div className="banner banner-info" data-testid="status-banner">
        Closed at review · confirmation number <span className="mono">{n}</span>.
      </div>
    );
  if (tx.returned)
    return (
      <div className="banner banner-warning" data-testid="status-banner">
        Declined at review (<span className="mono">{n}</span>): read the reviewer's comment below, correct the application,
        validate it again and resubmit.
      </div>
    );
  return null;
}
