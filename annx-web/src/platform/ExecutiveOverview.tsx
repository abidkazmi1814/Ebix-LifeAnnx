// Executive Overview (plan U3, D-4): headline counts only, one section per business the user has. Each count follows
// that business's own visibility, so it shows nothing the user could not already open.
import { Link } from "react-router-dom";
import { Card, ErrorBanner, useLoad } from "@lifeannx/components/ui";
import type { PlatformOverview } from "../api/types";
import { useApi, useAuth } from "../auth";
import { ANNUITY_HOME, BUSINESSES, LIFE_HOME } from "./businesses";
import { statusLine } from "./LifeDashboard";

type Tile = { label: string; value: number };

export function lifeOverviewTiles(life: NonNullable<PlatformOverview["life"]>): Tile[] | null {
  if (!life.available) return null;
  return [
    { label: "Life cases", value: life.cases },
    { label: "Overdue requirements", value: life.overdue_requirements },
    { label: "Open tasks", value: life.open_tasks },
    { label: "Legacy annuity cases", value: life.legacy_annuity_cases },
  ];
}

export function annuityOverviewTiles(a: NonNullable<PlatformOverview["annuity"]>): Tile[] {
  const tiles: Tile[] = [];
  if (a.transactions !== undefined) tiles.push({ label: "Annuity applications", value: a.transactions });
  if (a.review_queue !== undefined) tiles.push({ label: "Waiting for review", value: a.review_queue });
  if (a.awaiting_transmission !== undefined) tiles.push({ label: "Awaiting transmission", value: a.awaiting_transmission });
  tiles.push({ label: "Rejected by carrier", value: a.recent_rejects });
  return tiles;
}

function Tiles({ tiles, testId }: { tiles: Tile[]; testId: string }) {
  return (
    <div className="row gap wrap" data-testid={testId}>
      {tiles.map((t) => (
        <div key={t.label} className="tile">
          <span className="tile-value">{t.value}</span>
          <span className="small muted">{t.label}</span>
        </div>
      ))}
    </div>
  );
}

export function ExecutiveOverview() {
  const api = useApi();
  const { platform } = useAuth();
  const data = useLoad(() => api.platformOverview(), [api]);
  const o = data.data;
  const life = o?.life ? lifeOverviewTiles(o.life) : null;
  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Executive Overview</h1>
          <div className="muted">{platform?.tenant_name} · headline counts across your businesses</div>
        </div>
      </div>
      <ErrorBanner error={data.error} />
      {data.loading && !o && <p className="muted">Loading…</p>}
      {o && (
        <div className="grid-2">
          {o.life && (
            <Card
              title={`${BUSINESSES.life.name} — ${BUSINESSES.life.product}`}
              actions={<Link to={LIFE_HOME}>Open dashboard</Link>}
              testId="overview-life"
            >
              {life ? (
                <>
                  <Tiles tiles={life} testId="overview-life-tiles" />
                  {o.life.available && <div className="small">By status: {statusLine(o.life.by_status)}</div>}
                </>
              ) : (
                <p className="muted small">Your life role does not include reading cases.</p>
              )}
            </Card>
          )}
          {o.annuity && (
            <Card
              title={`${BUSINESSES.annuity.name} — ${BUSINESSES.annuity.product}`}
              actions={<Link to={ANNUITY_HOME}>Open dashboard</Link>}
              testId="overview-annuity"
            >
              <Tiles tiles={annuityOverviewTiles(o.annuity)} testId="overview-annuity-tiles" />
              {o.annuity.by_status && <div className="small">By status: {statusLine(o.annuity.by_status)}</div>}
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
