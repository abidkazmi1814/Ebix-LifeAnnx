// Platform pages of the unified Ebix LifeAnnx web app (plan U2): business selection, the header switcher, and the
// guard that keeps users out of a business they have no access to (the server refuses its APIs as well).
import type { ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useLoad } from "@lifeannx/components/ui";
import type { BusinessId, PlatformOverview } from "../api/types";
import { useApi, useAuth } from "../auth";
import { PRODUCT_NAME } from "../pages/login/Brand";
import {
  BUSINESSES,
  BUSINESS_ORDER,
  OVERVIEW_PATH,
  SELECTION_PATH,
  businessOfPath,
  landingPath,
} from "./businesses";
import { annuityOverviewTiles, lifeOverviewTiles } from "./ExecutiveOverview";

/** Two headline counts per card, from the same figures as the Executive Overview. */
function cardCounts(id: BusinessId, o: PlatformOverview | null | undefined): { label: string; value: number }[] {
  if (id === "life" && o?.life) return (lifeOverviewTiles(o.life) ?? []).slice(0, 2);
  if (id === "annuity" && o?.annuity) return annuityOverviewTiles(o.annuity).slice(0, 2);
  return [];
}

export function BusinessSelection() {
  const { platform, businesses } = useAuth();
  const api = useApi();
  const overview = useLoad(() => api.platformOverview(), [api]);
  const mine = BUSINESS_ORDER.filter((b) => businesses.includes(b));
  return (
    <div className="stack business-selection">
      <div>
        <h1>Welcome to {PRODUCT_NAME}</h1>
        <p className="muted">
          {platform?.name} · {platform?.tenant_name}
        </p>
      </div>
      <h2>Select Your Business</h2>
      <div className="business-cards">
        {mine.map((id) => {
          const b = BUSINESSES[id];
          return (
            <Link key={id} to={b.home} className="card business-card" data-testid={`business-card-${id}`}>
              <span className="business-card-name">{b.name}</span>
              <span className="business-card-product">{b.product}</span>
              <span className="muted small">{b.summary}</span>
              <span className="business-card-counts" data-testid={`business-counts-${id}`}>
                {cardCounts(id, overview.data).map((c) => (
                  <span key={c.label}>
                    <strong>{c.value}</strong> <span className="small muted">{c.label}</span>
                  </span>
                ))}
              </span>
              <span className="btn btn-primary">Open {b.name} Dashboard</span>
            </Link>
          );
        })}
        {mine.length > 1 && (
          <Link to={OVERVIEW_PATH} className="card business-card business-card-overview" data-testid="business-card-overview">
            <span className="business-card-name">Executive Overview</span>
            <span className="business-card-product">Both businesses</span>
            <span className="muted small">Headline counts for Life Insurance and Annuity side by side.</span>
            <span className="btn">Open Executive Overview</span>
          </Link>
        )}
      </div>
      {mine.length === 0 && <NoBusiness />}
    </div>
  );
}

/** Header control: the business being worked in, and a one-click switch to the user's other business. */
export function BusinessSwitcher() {
  const { businesses } = useAuth();
  const { pathname } = useLocation();
  const current = businessOfPath(pathname);
  const mine = BUSINESS_ORDER.filter((b) => businesses.includes(b));
  if (mine.length < 2) {
    // One business: name it (also on a page of the other business, which only explains the missing access).
    return mine.length ? <span className="business-current">{BUSINESSES[mine[0]].name}</span> : null;
  }
  return (
    <nav className="business-switcher" aria-label="Business">
      <NavLink to={SELECTION_PATH} title="All businesses" end>
        All
      </NavLink>
      <NavLink to={OVERVIEW_PATH} title="Executive Overview" data-testid="switch-overview">
        Overview
      </NavLink>
      {mine.map((id) => (
        <NavLink
          key={id}
          to={BUSINESSES[id].home}
          className={current === id ? "active" : undefined}
          aria-current={current === id ? "page" : undefined}
          data-testid={`switch-${id}`}
        >
          {BUSINESSES[id].name}
        </NavLink>
      ))}
    </nav>
  );
}

function NoBusiness() {
  return (
    <p className="muted" data-testid="no-business">
      Your account does not have access to a business yet. Ask your administrator to give you access.
    </p>
  );
}

export function NoAccessPage() {
  return (
    <div className="stack">
      <h1>No business access</h1>
      <NoBusiness />
    </div>
  );
}

/** Shows the page only to users with the business; others get an explanation, never the page. */
export function RequireBusiness({ business, children }: { business: BusinessId; children: ReactNode }) {
  const { hasBusiness, businesses } = useAuth();
  if (hasBusiness(business)) return <>{children}</>;
  const b = BUSINESSES[business];
  return (
    <div className="stack" role="alert" data-testid="business-denied">
      <h1>No access to {b.name}</h1>
      <p className="muted">
        You do not have access to {b.name} ({b.product}). Ask your administrator if you need it.
      </p>
      <p>
        <Link to={landingPath(businesses)}>Go to your businesses</Link>
      </p>
    </div>
  );
}
