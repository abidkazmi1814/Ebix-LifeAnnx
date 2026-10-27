import { Link } from "react-router-dom";
import { Badge, Card, ErrorBanner, formatDate, useLoad } from "@lifeannx/components/ui";
import type { Dashboard } from "../api/types";
import { fetchHealth } from "../api/client";
import { useApi, useAuth } from "../auth";

// Build plan from docs/annx/00-assessment-and-plan.md §8.
const INCREMENTS: [string, boolean][] = [
  ["0 · Foundation: dev database, migrations, seed, sign-in", true],
  ["1 · Organization: business units, roles from actions", true],
  ["2 · Carrier product onboarding", true],
  ["3 · Distributor shelf and restrictions", true],
  ["4 · Suitability questions and review stop", true],
  ["5 · Application wizard and Status of Business", true],
  ["6 · Validation, documents and attachments", false],
  ["7 · Submission, review, notifications, dashboard", true],
  ["8 · Simulated transmission and rejects", true],
  ["9 · AI assistance", true],
  ["10 · Audit, end-to-end test, integration plan", true],
];

export function Home() {
  const { me } = useAuth();
  const api = useApi();
  const health = useLoad(() => fetchHealth(), []);
  const catalogue = useLoad(() => api.actions(), [api]);
  const units = useLoad(() => api.businessUnits(), [api]);
  const unitName = Object.fromEntries((units.data ?? []).map((u) => [u.id, u.name]));
  const label = Object.fromEntries((catalogue.data ?? []).map((a) => [a.code, a.label]));

  // One line per action with where it applies.
  const access = (me?.actions ?? []).map((action) => {
    const scopes = (me?.grants ?? []).filter((g) => g.action === action).map((g) => g.business_unit_id);
    const where = scopes.includes(null)
      ? "All business units"
      : scopes.map((s) => `${unitName[s ?? ""] ?? "…"} and below`).join(", ");
    return { action, where };
  });

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Welcome, {me?.name}</h1>
          <div className="muted">
            {me?.persona && <>{me.persona} · </>}
            {me?.partner_name} · partner code <span className="mono">{me?.partner_code}</span>
            {me?.home_unit_name && <> · home unit {me.home_unit_name}</>}
          </div>
        </div>
        <Badge tone="info">{me?.partner_type}</Badge>
      </div>
      <DashboardCard />
      <div className="grid-2">
        <Card title="My access" testId="access-card">
          {access.length === 0 ? (
            <p className="muted">You have no roles yet. Ask your firm administrator to assign one.</p>
          ) : (
            <table className="table compact">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Applies to</th>
                </tr>
              </thead>
              <tbody>
                {access.map((a) => (
                  <tr key={a.action}>
                    <td>{label[a.action] ?? a.action}</td>
                    <td className="small">{a.where}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
        <div className="stack">
          <Card title="Environment" testId="environment-card">
            <ErrorBanner error={health.error} />
            {health.data && (
              <dl className="facts">
                <div>
                  <dt>Environment</dt>
                  <dd>
                    <Badge tone="warning">{health.data.env}</Badge>
                  </dd>
                </div>
                <div>
                  <dt>Database</dt>
                  <dd className="mono" data-testid="database-label">
                    {health.data.database}
                  </dd>
                </div>
                <div>
                  <dt>Schema revision</dt>
                  <dd className="mono">{health.data.schema_revision ?? "—"}</dd>
                </div>
              </dl>
            )}
            <p className="small muted">
              Annx runs on its own development database. It never connects to LifeAnnx or production data.
            </p>
          </Card>
          <Card title="Prototype build progress">
            <ul className="checks">
              {INCREMENTS.map(([text, done]) => (
                <li key={text}>
                  <Badge tone={done ? "success" : "neutral"}>{done ? "done" : "planned"}</Badge> {text}
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}

function DashboardCard() {
  const api = useApi();
  const dash = useLoad(() => api.dashboard(), [api]);
  return (
    <Card title="Dashboard (prototype view)" testId="dashboard">
      <ErrorBanner error={dash.error} />
      {dash.data && <DashboardView data={dash.data} />}
    </Card>
  );
}

/** Built only from documented data (plan §7): counts by status, my work, review queue, products, rejects. */
export function DashboardView({ data }: { data: Dashboard }) {
  const tiles: { label: string; value: string | number; to?: string }[] = [];
  if (data.my_pending !== undefined) tiles.push({ label: "My pending applications", value: data.my_pending, to: "/transactions" });
  if (data.returned_to_me?.length) tiles.push({ label: "Declined at review, back with me", value: data.returned_to_me.length, to: "/transactions" });
  if (data.awaiting_transmission !== undefined) tiles.push({ label: "Awaiting transmission", value: data.awaiting_transmission, to: "/transmission" });
  if (data.recent_rejects.length) tiles.push({ label: "Rejected by carrier", value: data.recent_rejects.length, to: "/transactions" });
  if (data.review_queue) tiles.push({ label: "Waiting for review", value: data.review_queue.count, to: "/review" });
  if (data.products_awaiting_activation) tiles.push({ label: "Products available but switched off", value: data.products_awaiting_activation.length, to: "/shelf" });
  if (data.carrier_scheduled_products) tiles.push({ label: "Scheduled carrier products", value: data.carrier_scheduled_products.length, to: "/products" });
  tiles.push({ label: "Unread notifications", value: data.unread_notifications, to: "/notifications" });
  return (
    <div className="stack">
      <div className="row gap wrap" data-testid="tiles">
        {tiles.map((t) => (
          <Link key={t.label} to={t.to ?? "/"} className="tile" data-testid="tile">
            <span className="tile-value">{t.value}</span>
            <span className="small muted">{t.label}</span>
          </Link>
        ))}
      </div>
      {data.status_counts && (
        <div className="small" data-testid="status-counts">
          By status in your business units:{" "}
          {Object.keys(data.status_counts).length === 0
            ? "none yet"
            : Object.entries(data.status_counts)
                .map(([s, n]) => `${s.replace(/_/g, " ")} ${n}`)
                .join(" · ")}
        </div>
      )}
      {data.review_queue?.oldest_submitted_at && (
        <div className="small muted">Oldest case waiting since {formatDate(data.review_queue.oldest_submitted_at, true)}</div>
      )}
      {data.recent_rejects.length > 0 && (
        <ul className="plain small" data-testid="rejects">
          {data.recent_rejects.map((r) => (
            <li key={r.id}>
              <Badge tone="danger">rejected</Badge>{" "}
              <Link to={`/transactions/${r.id}`}>
                {r.confirmation_number} {r.owner_name}
              </Link>{" "}
              <span className="muted">
                {r.reject_code}: {r.reject_reason}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
