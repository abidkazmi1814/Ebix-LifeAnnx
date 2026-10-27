import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import { AuditPage, IntegrationsPage, RuleSetsPage } from "./pages/AdminPages";
import { CaseDetailPage } from "./pages/CaseDetailPage";
import { CasesPage } from "./pages/CasesPage";
import { ReviewPage } from "./pages/ReviewPage";
import { ReviewsPage } from "./pages/ReviewsPage";
import { SignIn } from "./pages/SignIn";

function Shell() {
  const { me, loading, signOut, can } = useAuth();
  if (loading) return <p className="muted pad">Loading…</p>;
  if (!me) return <SignIn />;
  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">LifeAnnx</div>
        <nav>
          <NavLink to="/cases">Cases</NavLink>
          <NavLink to="/reviews">Best-interest reviews</NavLink>
          {can("ruleset:view") && <NavLink to="/rule-sets">Rules</NavLink>}
          {can("audit:read") && <NavLink to="/audit">Audit</NavLink>}
          {can("integration:write") && <NavLink to="/integrations">Integrations</NavLink>}
        </nav>
        <div className="who">
          <span data-testid="whoami">
            {me.name} · {me.role.replace("_", " ")}
          </span>
          <span className="small muted">{me.tenant_name}</span>
          <button className="btn btn-small" onClick={signOut}>
            Sign out
          </button>
        </div>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Navigate to="/cases" replace />} />
          <Route path="/cases" element={<CasesPage />} />
          <Route path="/cases/:caseId" element={<CaseDetailPage />} />
          <Route path="/reviews" element={<ReviewsPage />} />
          <Route path="/reviews/:reviewId" element={<ReviewPage />} />
          <Route path="/rule-sets" element={<RuleSetsPage />} />
          <Route path="/audit" element={<AuditPage />} />
          <Route path="/integrations" element={<IntegrationsPage />} />
          <Route path="*" element={<Navigate to="/cases" replace />} />
        </Routes>
      </main>
      <footer className="footer small muted">
        Rules decide, AI assists, people approve. Carriers remain the system of record. Fictional data only.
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
