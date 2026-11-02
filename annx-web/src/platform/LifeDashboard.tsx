// Life Insurance dashboard (plan U3, D-1): figures from LifeAnnx data, life cases only. LifeAnnx's annuity cases
// are listed apart as legacy — annuity order entry belongs to the Annuity business (Annx).
import { Link } from "react-router-dom";
import { useAuth as useLifeAnnxAuth } from "@lifeannx/auth";
import { Badge, Card, Empty, ErrorBanner, StatusBadge, formatDate, useLoad } from "@lifeannx/components/ui";
import type { LifeCaseBrief, LifeCounts } from "../api/types";
import { useApi, useAuth } from "../auth";
import { LIFE_HOME } from "./businesses";

const caseLink = (id: string) => `${LIFE_HOME}/cases/${id}`;

export function lifeTiles(c: LifeCounts): { label: string; value: number; to: string }[] {
  return [
    { label: "Life cases", value: c.cases, to: `${LIFE_HOME}/cases` },
    { label: "Open requirements", value: c.open_requirements, to: `${LIFE_HOME}/cases` },
    { label: "Overdue requirements", value: c.overdue_requirements, to: `${LIFE_HOME}/cases` },
    { label: "Cases with overdue requirements", value: c.cases_with_overdue, to: `${LIFE_HOME}/cases` },
    { label: "Open tasks", value: c.open_tasks, to: `${LIFE_HOME}/cases` },
  ];
}

export function statusLine(byStatus: Record<string, number>): string {
  const entries = Object.entries(byStatus);
  return entries.length ? entries.map(([s, n]) => `${s.replace(/_/g, " ")} ${n}`).join(" · ") : "none yet";
}

function CaseTable({ rows, testId }: { rows: LifeCaseBrief[]; testId: string }) {
  if (!rows.length) return <Empty>None.</Empty>;
  return (
    <table className="table compact" data-testid={testId}>
      <thead>
        <tr>
          <th>Case</th>
          <th>Client</th>
          <th>Product</th>
          <th>Status</th>
          <th>Overdue</th>
          <th>Updated</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((c) => (
          <tr key={c.id}>
            <td>
              <Link to={caseLink(c.id)} className="mono strong">
                {c.case_number}
              </Link>
            </td>
            <td>{c.client_name}</td>
            <td>
              {c.product_name}
              <div className="small muted">{c.product_type.replace(/_/g, " ").toUpperCase()}</div>
            </td>
            <td>
              <StatusBadge status={c.status} />
              {(c.status === "draft" || c.status === "nigo") && (
                <div className="small">
                  <Link to={`${caseLink(c.id)}/application`}>Continue application</Link>
                </div>
              )}
            </td>
            <td>{c.overdue_requirements ? <Badge tone="danger">{c.overdue_requirements}</Badge> : "—"}</td>
            <td className="small">{formatDate(c.updated_at)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function LifeDashboardPage() {
  const api = useApi();
  const { platform } = useAuth();
  const { can } = useLifeAnnxAuth();
  const dash = useLoad(() => api.lifeDashboard(), [api]);
  const d = dash.data;
  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Life Insurance dashboard</h1>
          <div className="muted">
            {platform?.tenant_name} · LifeAnnx
            {d && <> · {d.scope === "all" ? "all cases of your organization" : "your cases"}</>}
          </div>
        </div>
        <div className="row gap">
          <Badge tone="info">Life Insurance</Badge>
          {/* Same place and style as "New application" on the annuity Status of Business page; opens the life
              workflow only, for the LifeAnnx roles that may create cases (advisors, case managers, administrators). */}
          {can("case:edit") && (
            <Link className="btn btn-primary" to={`${LIFE_HOME}/new`} data-testid="life-new-application">
              Create new application
            </Link>
          )}
        </div>
      </div>
      <ErrorBanner error={dash.error} />
      {dash.loading && !d && <p className="muted">Loading…</p>}
      {d && (
        <>
          <Card title="Life cases at a glance" testId="life-tiles">
            <div className="row gap wrap">
              {lifeTiles(d.counts).map((t) => (
                <Link key={t.label} to={t.to} className="tile" data-testid="tile">
                  <span className="tile-value">{t.value}</span>
                  <span className="small muted">{t.label}</span>
                </Link>
              ))}
            </div>
            <div className="small" data-testid="life-status-counts">
              By status: {statusLine(d.counts.by_status)}
            </div>
          </Card>
          <div className="grid-2">
            <Card title="Needs attention: overdue requirements">
              <CaseTable rows={d.attention} testId="life-attention" />
            </Card>
            <Card title="Recently updated life cases" actions={<Link to={`${LIFE_HOME}/cases`}>All cases</Link>}>
              <CaseTable rows={d.recent} testId="life-recent" />
            </Card>
          </div>
          {d.legacy_annuity.length > 0 && (
            <Card title="Legacy annuity cases in LifeAnnx" testId="life-legacy">
              <p className="small muted">
                These annuity cases were entered in LifeAnnx before annuity order entry moved to the Annuity business
                (Annx). They are kept as they are and not counted in the life figures above.
              </p>
              <ul className="plain small">
                {d.legacy_annuity.map((c) => (
                  <li key={c.id}>
                    <Badge tone="neutral">legacy</Badge>{" "}
                    <Link to={caseLink(c.id)} className="mono">
                      {c.case_number}
                    </Link>{" "}
                    {c.product_name} · {c.product_type.toUpperCase()} · <StatusBadge status={c.status} />
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
