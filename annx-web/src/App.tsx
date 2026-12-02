import type { ReactNode } from "react";
import { BrowserRouter, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import { SantaWalker } from "./components/SantaWalker";
import { NAV_ITEMS, canOpen, visibleNav } from "./nav";
import { Home } from "./pages/Home";
import { OrganizationPage } from "./pages/organization/OrganizationPage";
import { ProductsPage } from "./pages/products/ProductsPage";
import { RestrictionsPage } from "./pages/restrictions/RestrictionsPage";
import { ShelfPage } from "./pages/shelf/ShelfPage";
import { SuitabilityPage } from "./pages/suitability/SuitabilityPage";
import { NotificationsPage, NotificationBell } from "./pages/review/Notifications";
import { ReviewQueue } from "./pages/review/ReviewQueue";
import { TransmissionPage } from "./pages/transmission/TransmissionPage";
import { AuditPage } from "./pages/audit/AuditPage";
import { NewTransaction } from "./pages/transactions/NewTransaction";
import { StatusOfBusiness } from "./pages/transactions/StatusOfBusiness";
import { Wizard } from "./pages/transactions/Wizard";
import { BrandLogo, PRODUCT_NAME } from "./pages/login/Brand";
import { LoginPage } from "./pages/login/LoginPage";
import { ForgotPassword, ResetPassword, SsoComplete } from "./pages/login/PasswordPages";
import {
  ANNUITY_HOME,
  LIFE_HOME,
  NO_ACCESS_PATH,
  OVERVIEW_PATH,
  SELECTION_PATH,
  businessOfPath,
  landingPath,
} from "./platform/businesses";
import { ExecutiveOverview } from "./platform/ExecutiveOverview";
import { LifeAnnxSession, LifeBusiness, LifeLinkRedirect, LifeNav } from "./platform/LifeBusiness";
import { BusinessSelection, BusinessSwitcher, NoAccessPage, RequireBusiness } from "./platform/PlatformPages";

/** Pages for signed-out users; anything else goes to the sign-in page. */
function PublicRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/sso/complete" element={<SsoComplete />} />
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}

// Annx pages that users without annuity access are told about, instead of being moved elsewhere silently.
const ANNUITY_PATHS = [...new Set([ANNUITY_HOME, ...NAV_ITEMS.map((i) => i.to), "/notifications"])];

/** The LifeAnnx pages need LifeAnnx's own session context; it exists only for users with the life business. */
function WithLifeSession({ children }: { children: ReactNode }) {
  const { token, hasBusiness } = useAuth();
  if (token && hasBusiness("life")) return <LifeAnnxSession token={token}>{children}</LifeAnnxSession>;
  return <>{children}</>;
}

function Shell() {
  const { platform, me, loading, signOut, can, businesses, hasBusiness } = useAuth();
  const { pathname } = useLocation();
  if (loading) return <p className="muted pad">Loading…</p>;
  if (!platform) return <PublicRoutes />;
  const business = businessOfPath(pathname);
  const annuity = hasBusiness("annuity");
  const life = hasBusiness("life");
  return (
    <WithLifeSession>
      <div className="app">
        <header className="topbar">
          <div className="brand">
            <BrandLogo className="brand-logo-sm" /> {PRODUCT_NAME} <span className="annx-tag">prototype</span>
          </div>
          <BusinessSwitcher />
          <nav aria-label="Main">
            {business === "annuity" &&
              annuity &&
              visibleNav(can).map((item) => (
                <NavLink key={item.to} to={item.to} end={item.to === ANNUITY_HOME}>
                  {item.label}
                </NavLink>
              ))}
            {business === "life" && life && <LifeNav />}
          </nav>
          <div className="who">
            <span data-testid="whoami">
              {platform.name}
              {business === "annuity" && me?.persona && <span className="muted"> · {me.persona}</span>}
            </span>
            <span className="small muted">
              {business === "annuity" && me ? `${me.partner_name} (${me.partner_type})` : platform.tenant_name}
            </span>
            {me && <NotificationBell />}
            <button className="btn btn-small" onClick={() => void signOut()}>
              Sign out
            </button>
          </div>
        </header>
        <main className="content">
          <Routes>
            <Route path="/" element={<Navigate to={landingPath(businesses)} replace />} />
            <Route path={SELECTION_PATH} element={<BusinessSelection />} />
            <Route path={NO_ACCESS_PATH} element={<NoAccessPage />} />
            <Route path={OVERVIEW_PATH} element={<ExecutiveOverview />} />

            {/* Life Insurance: the LifeAnnx pages, behind life access. */}
            <Route
              path={`${LIFE_HOME}/*`}
              element={
                <RequireBusiness business="life">
                  <LifeBusiness />
                </RequireBusiness>
              }
            />
            <Route path="/cases/*" element={<LifeLinkRedirect />} />
            <Route path="/reviews/*" element={<LifeLinkRedirect />} />

            {/* Annuity: the Annx pages, behind annuity access; each still checks the user's Annx actions. */}
            {annuity && me ? (
              <>
                <Route path={ANNUITY_HOME} element={<Home />} />
                {canOpen("/transactions", can) && (
                  <>
                    <Route path="/transactions" element={<StatusOfBusiness />} />
                    <Route path="/transactions/new" element={<NewTransaction />} />
                    <Route path="/transactions/:id" element={<Wizard />} />
                  </>
                )}
                {canOpen("/review", can) && <Route path="/review" element={<ReviewQueue />} />}
                <Route path="/notifications" element={<NotificationsPage />} />
                {canOpen("/audit", can) && <Route path="/audit" element={<AuditPage />} />}
                {canOpen("/transmission", can) && <Route path="/transmission" element={<TransmissionPage />} />}
                {canOpen("/products", can) && <Route path="/products" element={<ProductsPage />} />}
                {canOpen("/shelf", can) && <Route path="/shelf" element={<ShelfPage />} />}
                {canOpen("/restrictions", can) && <Route path="/restrictions" element={<RestrictionsPage />} />}
                {canOpen("/suitability", can) && <Route path="/suitability" element={<SuitabilityPage />} />}
                {canOpen("/organization", can) && <Route path="/organization" element={<OrganizationPage />} />}
              </>
            ) : (
              ANNUITY_PATHS.map((path) => (
                <Route key={path} path={`${path}/*`} element={<RequireBusiness business="annuity">{null}</RequireBusiness>} />
              ))
            )}

            <Route path="/login" element={<Navigate to="/" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <footer className="footer small muted">
          Ebix LifeAnnx prototype · Life Insurance (LifeAnnx) and Annuity (Annx) · synthetic data only · rules decide,
          AI assists, people approve.
        </footer>
      </div>
    </WithLifeSession>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Shell />
      </BrowserRouter>
      <SantaWalker />
    </AuthProvider>
  );
}
