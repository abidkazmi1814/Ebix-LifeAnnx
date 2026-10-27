import { useState } from "react";
import type { RuleSetDetail } from "../api/types";
import { useApi, useAuth } from "../auth";
import { Badge, Card, Empty, ErrorBanner, SeverityBadge, StatusBadge, formatDate, useAction, useLoad } from "../components/ui";

export function RuleSetsPage() {
  const api = useApi();
  const { can, me } = useAuth();
  const sets = useLoad(() => api.ruleSets(), [api]);
  const [open, setOpen] = useState<RuleSetDetail | null>(null);
  const action = useAction();

  return (
    <div className="stack">
      <Card title="Rule sets">
        <p className="small muted">
          Rules are versioned data. A new version must be activated by a different admin from the one who created it.
        </p>
        <ErrorBanner error={sets.error ?? action.error} />
        {!sets.data?.length ? (
          <Empty>No rule sets.</Empty>
        ) : (
          <table className="table">
            <thead>
              <tr><th>Name</th><th>Version</th><th>Status</th><th>Rules</th><th>Activated</th><th /></tr>
            </thead>
            <tbody>
              {sets.data.map((s) => (
                <tr key={s.id}>
                  <td>{s.name}</td>
                  <td>v{s.version}</td>
                  <td><StatusBadge status={s.status} /></td>
                  <td>{s.rule_count}</td>
                  <td className="small">{formatDate(s.activated_at, true)}</td>
                  <td className="row gap">
                    <button className="btn btn-small" onClick={() => action.run(async () => setOpen(await api.ruleSet(s.id)))}>
                      View
                    </button>
                    {can("ruleset:manage") && s.status === "draft" && (
                      <button
                        className="btn btn-small btn-primary"
                        disabled={action.busy || s.created_by === me?.user_id}
                        title={s.created_by === me?.user_id ? "Four-eyes: another admin must activate" : undefined}
                        onClick={() =>
                          action.run(async () => {
                            await api.activateRuleSet(s.id);
                            await sets.reload();
                          })
                        }
                      >
                        Activate
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      {open && (
        <Card title={`${open.name} v${open.version}`} actions={<button className="btn btn-small" onClick={() => setOpen(null)}>Close</button>}>
          <table className="table compact">
            <thead>
              <tr><th>Code</th><th>Severity</th><th>Applies to</th><th>Message</th><th>Logic</th></tr>
            </thead>
            <tbody>
              {open.rules.map((r) => (
                <tr key={r.code}>
                  <td className="mono strong">{r.code}</td>
                  <td><SeverityBadge severity={r.severity} /></td>
                  <td className="small">{r.applies_to.join(", ")}</td>
                  <td>
                    {r.message}
                    <div className="small muted">Owner: {r.owner}</div>
                  </td>
                  <td>
                    <code className="logic">{JSON.stringify(r.when ? { when: r.when, logic: r.logic } : r.logic)}</code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

export function AuditPage() {
  const api = useApi();
  const events = useLoad(() => api.auditEvents(), [api]);
  const action = useAction();
  const [verify, setVerify] = useState<Awaited<ReturnType<typeof api.verifyAudit>> | null>(null);

  const exportCsv = () =>
    action.run(async () => {
      const csv = await api.auditCsv();
      const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = "lifeannx-audit.csv";
      a.click();
      URL.revokeObjectURL(url);
    });

  return (
    <Card
      title="Audit log"
      actions={
        <div className="row gap">
          <button className="btn" onClick={() => action.run(async () => setVerify(await api.verifyAudit()))}>
            Verify chain
          </button>
          <button className="btn" onClick={exportCsv}>
            Export CSV
          </button>
        </div>
      }
    >
      <ErrorBanner error={events.error ?? action.error} />
      {verify && (
        <div className={`banner ${verify.ok ? "banner-success" : "banner-danger"}`} data-testid="audit-verify">
          {verify.ok
            ? `Chain intact: ${verify.events_checked} events verified.`
            : `Chain broken at event #${verify.first_bad_seq}: ${verify.reason}`}
        </div>
      )}
      <div className="table-wrap">
        <table className="table compact">
          <thead>
            <tr><th>#</th><th>When</th><th>Actor</th><th>Action</th><th>Entity</th><th>Hash</th></tr>
          </thead>
          <tbody>
            {(events.data ?? []).map((e) => (
              <tr key={e.seq}>
                <td>{e.seq}</td>
                <td className="small">{formatDate(e.created_at, true)}</td>
                <td><Badge tone="neutral">{e.actor_kind}</Badge></td>
                <td className="mono small">{e.action}</td>
                <td className="small">{e.entity_type}</td>
                <td className="mono small muted">{e.hash.slice(0, 12)}…</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export function IntegrationsPage() {
  const api = useApi();
  const dead = useLoad(() => api.deadLetters(), [api]);
  const action = useAction();
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Awaited<ReturnType<typeof api.importStatusCsv>> | null>(null);

  return (
    <div className="stack">
      <Card title="Import carrier status events (CSV)">
        <p className="small muted">
          Columns: event_id, partner_ref, event_type, occurred_at, status, requirement_code, description, sla_days,
          detail. Event types: status, nigo_return, requirement_opened, requirement_received, transfer, issued.
          Re-importing the same rows is safe; rows that cannot be applied go to dead letters.
        </p>
        <div className="row gap">
          <input type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <button
            className="btn btn-primary"
            disabled={!file || action.busy}
            onClick={() =>
              action.run(async () => {
                if (!file) return;
                setResult(await api.importStatusCsv(file));
                await dead.reload();
              })
            }
          >
            Import
          </button>
        </div>
        <ErrorBanner error={action.error} />
        {result && (
          <div className="banner banner-info">
            {result.rows_total} rows: {result.applied} applied, {result.duplicates} duplicates skipped,{" "}
            {result.dead_lettered} dead-lettered.
          </div>
        )}
      </Card>
      <Card title="Dead letters">
        {!dead.data?.length ? (
          <Empty>No dead letters.</Empty>
        ) : (
          <table className="table compact">
            <thead>
              <tr><th>Row</th><th>Partner ref</th><th>Event</th><th>Error</th><th>When</th></tr>
            </thead>
            <tbody>
              {dead.data.map((d) => (
                <tr key={d.id}>
                  <td>{d.row_number}</td>
                  <td className="mono small">{d.raw.partner_ref || "—"}</td>
                  <td className="small">{d.raw.event_type}</td>
                  <td>{d.error}</td>
                  <td className="small">{formatDate(d.created_at, true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
