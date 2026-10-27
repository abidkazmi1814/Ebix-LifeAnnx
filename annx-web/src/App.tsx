import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import { canOpen, visibleNav } from "./nav";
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
import { SignIn } from "./pages/SignIn";

function Shell() {
  const { me, loading, signOut, can } = useAuth();
  if (loading) return <p className="muted pad">Loading…</p>;
  if (!me) return <SignIn />;
  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          LifeAnnx <span className="annx-product">Annx</span> <span className="annx-tag">prototype</span>
        </div>
        <nav aria-label="Main">
          {visibleNav(can).map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === "/"}>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="who">
          <span data-testid="whoami">
            {me.name}
            {me.persona && <span className="muted"> · {me.persona}</span>}
          </span>
          <span className="small muted">
            {me.partner_name} ({me.partner_type})
          </span>
          <NotificationBell />
          <button className="btn btn-small" onClick={signOut}>
            Sign out
          </button>
        </div>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Home />} />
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
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="footer small muted">
        Annx prototype · LifeAnnx product family · synthetic data only · rules decide, AI assists, people approve.
      </footer>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Shell />
      </BrowserRouter>
    </AuthProvider>
  );
}
