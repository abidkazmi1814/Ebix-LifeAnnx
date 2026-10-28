// The Life Insurance business: the existing LifeAnnx pages, hosted unchanged (imported read-only through the
// @lifeannx alias). They talk to /api/v1, which the same server now serves behind life access (plan U1).
import type { ReactNode } from "react";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider as LifeAnnxAuthProvider, useAuth as useLifeAnnxAuth } from "@lifeannx/auth";
import { AuditPage, IntegrationsPage, RuleSetsPage } from "@lifeannx/pages/AdminPages";
import { CaseDetailPage } from "@lifeannx/pages/CaseDetailPage";
import { CasesPage } from "@lifeannx/pages/CasesPage";
import { ReviewPage } from "@lifeannx/pages/ReviewPage";
import { ReviewsPage } from "@lifeannx/pages/ReviewsPage";
import { LIFEANNX_STORAGE_KEY } from "../auth";
import { LIFE_HOME, LIFE_NAV } from "./businesses";
import { LifeApplication } from "./LifeApplication";
import { LifeDashboardPage } from "./LifeDashboard";
import { LifeProducts } from "./LifeProducts";
import { NewLifeCase } from "./NewLifeCase";

/**
 * Gives the LifeAnnx pages the platform session. LifeAnnx's own provider reads its bearer token from
 * sessionStorage when it mounts, so the token is put there first; the provider is re-created if the token changes.
 */
export function LifeAnnxSession({ token, children }: { token: string; children: ReactNode }) {
  try {
    if (sessionStorage.getItem(LIFEANNX_STORAGE_KEY) !== token) sessionStorage.setItem(LIFEANNX_STORAGE_KEY, token);
  } catch {
    /* storage unavailable: the LifeAnnx pages show their sign-in error */
  }
  return <LifeAnnxAuthProvider key={token}>{children}</LifeAnnxAuthProvider>;
}

export function LifeNav() {
  const { can } = useLifeAnnxAuth();
  return (
    <>
      {LIFE_NAV.filter((i) => !i.permission || can(i.permission)).map((item) => (
        <NavLink key={item.to} to={item.to} end={item.to === LIFE_HOME}>
          {item.label}
        </NavLink>
      ))}
    </>
  );
}

export function LifeBusiness() {
  const { me, loading } = useLifeAnnxAuth();
  if (loading) return <p className="muted pad">Loading Life Insurance…</p>;
  if (!me) {
    return (
      <p className="muted pad" role="alert">
        Life Insurance could not be opened. Sign out and sign in again.
      </p>
    );
  }
  return (
    <Routes>
      <Route index element={<LifeDashboardPage />} />
      <Route path="cases" element={<CasesPage />} />
      <Route path="cases/:caseId" element={<CaseDetailPage />} />
      <Route path="cases/:caseId/application" element={<LifeApplication />} />
      <Route path="new" element={<NewLifeCase />} />
      <Route path="products" element={<LifeProducts />} />
      <Route path="reviews" element={<ReviewsPage />} />
      <Route path="reviews/:reviewId" element={<ReviewPage />} />
      <Route path="rule-sets" element={<RuleSetsPage />} />
      <Route path="audit" element={<AuditPage />} />
      <Route path="integrations" element={<IntegrationsPage />} />
      <Route path="*" element={<Navigate to="cases" replace />} />
    </Routes>
  );
}

/** The LifeAnnx pages link to /cases/… and /reviews/…; those links open the same page inside the life business. */
export function LifeLinkRedirect() {
  const { pathname, search } = useLocation();
  return <Navigate to={`${LIFE_HOME}${pathname}${search}`} replace />;
}
