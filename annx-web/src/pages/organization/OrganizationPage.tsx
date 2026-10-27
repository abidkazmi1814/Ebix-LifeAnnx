import { useState } from "react";
import { RolesPanel } from "./RolesPanel";
import { UnitsPanel } from "./UnitsPanel";
import { UsersPanel } from "./UsersPanel";

const TABS = [
  { id: "units", label: "Business units" },
  { id: "roles", label: "Roles" },
  { id: "users", label: "Users" },
] as const;

export function OrganizationPage() {
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("units");
  return (
    <div className="stack">
      <div className="page-head">
        <h1>Organization</h1>
      </div>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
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
      {tab === "units" && <UnitsPanel />}
      {tab === "roles" && <RolesPanel />}
      {tab === "users" && <UsersPanel />}
    </div>
  );
}
