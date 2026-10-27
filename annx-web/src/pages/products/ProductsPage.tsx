import { useState } from "react";
import { useAuth } from "../../auth";
import { DistributorProfilesPanel } from "./DistributorProfilesPanel";
import { MessagesPanel } from "./MessagesPanel";
import { ProductProfilesPanel } from "./ProductProfilesPanel";

export function ProductsPage() {
  const { can } = useAuth();
  const tabs = [
    can("profile.activate") && { id: "products", label: "Product profiles" },
    can("profile.activate") && { id: "distributors", label: "Distributor profiles" },
    can("profile.upload") && { id: "messages", label: "Profile messages" },
  ].filter(Boolean) as { id: string; label: string }[];
  const [tab, setTab] = useState(tabs[0]?.id);

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Carrier product onboarding</h1>
          <div className="muted small">Upload → validate → deploy → activate (now or scheduled) → promote</div>
        </div>
      </div>
      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            className={`tab ${tab === t.id ? "active" : ""}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab === "products" && <ProductProfilesPanel />}
      {tab === "distributors" && <DistributorProfilesPanel />}
      {tab === "messages" && <MessagesPanel />}
    </div>
  );
}
