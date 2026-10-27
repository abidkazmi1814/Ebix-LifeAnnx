import { useMemo, useState } from "react";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { AuditEvent, AuditQuery, ChainCheck } from "../../api/types";
import { useApi } from "../../auth";

const PAGE = 50;

/** Audit (US-20): every configuration change, transaction action, AI output and decision, with user and time;
 * verify the hash chain; export a period as CSV. Events cannot be changed or deleted here (LA-AUD-04). */
export function AuditPage() {
  const api = useApi();
  const [q, setQ] = useState<AuditQuery>({ limit: PAGE, offset: 0 });
  const page = useLoad(() => api.audit(q), [api, q]);
  const action = useAction();
  const [check, setCheck] = useState<ChainCheck | null>(null);
  const [open, setOpen] = useState<number | null>(null);

  const actors = useMemo(() => {
    const m = new Map<string, string>();
    for (const e of page.data?.events ?? []) if (e.actor_id) m.set(e.actor_id, e.actor_name || e.actor_id);
    return [...m.entries()];
  }, [page.data]);

  const verify = () => action.run(async () => setCheck(await api.verifyAudit()));
  const exportCsv = () =>
    action.run(async () => {
      const csv = await api.exportAudit(q);
      const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `audit-${q.from ?? "start"}_${q.to ?? "now"}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    });
  const set = (patch: AuditQuery) => setQ({ ...q, ...patch, offset: 0 });
  const total = page.data?.total ?? 0;
  const offset = q.offset ?? 0;

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Audit</h1>
          <div className="muted small">Hash-chained, append-only record of your firm's changes and decisions (US-20)</div>
        </div>
        <div className="row gap">
          <button className="btn" disabled={action.busy} onClick={() => void verify()} data-testid="verify">
            Verify chain
          </button>
          <button className="btn btn-primary" disabled={action.busy} onClick={() => void exportCsv()}>
            Export period (CSV)
          </button>
        </div>
      </div>
      <ErrorBanner error={action.error} />
      {check && <ChainResult check={check} />}
      <Card title="Filters">
        <div className="form-grid">
          <label>
            <span>From</span>
            <input type="date" value={q.from ?? ""} onChange={(e) => set({ from: e.target.value || undefined })} />
          </label>
          <label>
            <span>To</span>
            <input type="date" value={q.to ?? ""} onChange={(e) => set({ to: e.target.value || undefined })} />
          </label>
          <label>
            <span>Action starts with</span>
            <input
              placeholder="annx.review"
              value={q.action ?? ""}
              onChange={(e) => set({ action: e.target.value.trim() || undefined })}
            />
          </label>
          <label>
            <span>Person</span>
            <select value={q.actor ?? ""} onChange={(e) => set({ actor: e.target.value || undefined })}>
              <option value="">Everyone</option>
              {actors.map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        </div>
      </Card>
      <Card title={`Events (${total})`} testId="audit-events">
        <ErrorBanner error={page.error} />
        {!page.data?.events.length ? (
          <Empty>No events match.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table compact">
              <thead>
                <tr>
                  <th>#</th>
                  <th>When</th>
                  <th>Who</th>
                  <th>Action</th>
                  <th>About</th>
                </tr>
              </thead>
              <tbody>
                {page.data.events.map((e) => (
                  <AuditRow key={e.seq} e={e} open={open === e.seq} onToggle={() => setOpen(open === e.seq ? null : e.seq)} />
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="row gap action-bar">
          <button className="btn btn-small" disabled={offset === 0} onClick={() => setQ({ ...q, offset: Math.max(0, offset - PAGE) })}>
            Newer
          </button>
          <span className="small muted">
            {total ? `${offset + 1}–${Math.min(offset + PAGE, total)} of ${total}` : ""}
          </span>
          <button className="btn btn-small" disabled={offset + PAGE >= total} onClick={() => setQ({ ...q, offset: offset + PAGE })}>
            Older
          </button>
        </div>
      </Card>
    </div>
  );
}

function AuditRow({ e, open, onToggle }: { e: AuditEvent; open: boolean; onToggle: () => void }) {
  return (
    <>
      <tr className="clickable" onClick={onToggle} data-testid="audit-row">
        <td className="mono small">{e.seq}</td>
        <td className="small">{formatDate(e.created_at, true)}</td>
        <td className="small">{e.actor_name || <span className="muted">{e.actor_kind}</span>}</td>
        <td className="mono small">{e.action}</td>
        <td className="small">
          {e.entity_type}
          {e.entity_id && <span className="muted mono"> {e.entity_id.slice(0, 8)}</span>}
        </td>
      </tr>
      {open && (
        <tr>
          <td colSpan={5}>
            <pre className="small" style={{ whiteSpace: "pre-wrap", margin: 0 }}>
              {JSON.stringify(e.payload, null, 2)}
            </pre>
            <div className="small muted mono">
              hash {e.hash.slice(0, 16)}… · previous {e.prev_hash.slice(0, 16)}…
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export function ChainResult({ check }: { check: ChainCheck }) {
  return check.ok ? (
    <div className="banner banner-success" data-testid="chain-result">
      <Badge tone="success">intact</Badge> All {check.events_checked} events verified: nothing changed or removed.
    </div>
  ) : (
    <div className="banner banner-danger" data-testid="chain-result">
      <Badge tone="danger">broken</Badge> Verification failed at event {check.first_bad_seq}: {check.reason}. {check.events_checked}{" "}
      events before it are intact.
    </div>
  );
}
