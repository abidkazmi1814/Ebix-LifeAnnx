// Life product catalogue (PRD gap assessment, Phase 3: FR-006, FR-013, FR-014, BR-03, BR-09, AC-12). LifeAnnx
// administrators (the role that manages rule sets) maintain it; a change makes a new version and retires the old one,
// so cases keep the product version they were created with. Every change is audited.
import { useState } from "react";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { LifeProduct } from "../api/types";
import { useApi } from "../auth";
import { typeLabel } from "./NewLifeCase";

const LIFE_TYPES = ["term_life", "whole_life", "ul", "iul", "vul"];
const ILLUSTRATED = new Set(["ul", "iul", "vul"]);
const EMPTY = { code: "", name: "", carrier_name: "", product_type: "term_life", illustration_version: "" };

export function LifeProducts() {
  const api = useApi();
  const [showRetired, setShowRetired] = useState(false);
  const list = useLoad(() => api.lifeProducts(showRetired), [api, showRetired]);
  const [form, setForm] = useState<typeof EMPTY>(EMPTY);
  const [editing, setEditing] = useState<string | null>(null); // code being changed
  const action = useAction();

  const fields = () => ({
    name: form.name,
    carrier_name: form.carrier_name,
    product_type: form.product_type,
    illustration_version: ILLUSTRATED.has(form.product_type) ? form.illustration_version || null : null,
  });
  const submit = () =>
    action.run(async () => {
      if (editing) await api.reviseLifeProduct(editing, fields());
      else await api.createLifeProduct({ code: form.code, ...fields() });
      setForm(EMPTY);
      setEditing(null);
      await list.reload();
    });
  const retire = (code: string) =>
    action.run(async () => {
      await api.retireLifeProduct(code);
      await list.reload();
    });
  const edit = (p: LifeProduct) => {
    setEditing(p.code);
    setForm({ code: p.code, name: p.name, carrier_name: p.carrier_name, product_type: p.product_type,
              illustration_version: p.illustration_version ?? "" });
  };

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Life products</h1>
          <div className="muted">The products advisors and case managers can start a new life case with.</div>
        </div>
        <label className="row gap small" htmlFor="show-retired">
          <input id="show-retired" type="checkbox" checked={showRetired} onChange={(e) => setShowRetired(e.target.checked)} />
          Show retired versions
        </label>
      </div>
      <ErrorBanner error={list.error ?? action.error} />
      <Card title="Catalogue" testId="life-catalogue">
        {!list.data?.length ? (
          <Empty>No life products yet.</Empty>
        ) : (
          <table className="table compact">
            <thead>
              <tr>
                <th>Code</th>
                <th>Product</th>
                <th>Type</th>
                <th>Version</th>
                <th>Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {list.data.map((p) => (
                <tr key={p.id}>
                  <td className="mono">{p.code}</td>
                  <td>
                    {p.name}
                    <div className="small muted">
                      {p.carrier_name}
                      {p.illustration_version && <> · illustration {p.illustration_version}</>}
                    </div>
                  </td>
                  <td>{typeLabel(p.product_type)}</td>
                  <td className="mono">v{p.version}</td>
                  <td>
                    {p.status === "active" ? (
                      <Badge tone="success">active</Badge>
                    ) : (
                      <Badge tone="neutral">retired {formatDate(p.retired_at)}</Badge>
                    )}
                  </td>
                  <td className="row gap">
                    {p.status === "active" && (
                      <>
                        <button className="btn btn-small" disabled={action.busy} onClick={() => edit(p)}>
                          Change
                        </button>
                        <button className="btn btn-small btn-danger" disabled={action.busy}
                                onClick={() => void retire(p.code)}>
                          Retire
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      <Card title={editing ? `Change ${editing} (creates a new version)` : "Add a life product"} testId="life-product-form">
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <div className="form-grid">
            <label>
              <span>Code</span>
              <input required disabled={!!editing} value={form.code} placeholder="TERM-10"
                     onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} />
            </label>
            <label>
              <span>Product name</span>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </label>
            <label>
              <span>Carrier</span>
              <input required value={form.carrier_name} onChange={(e) => setForm({ ...form, carrier_name: e.target.value })} />
            </label>
            <label>
              <span>Type</span>
              <select value={form.product_type} onChange={(e) => setForm({ ...form, product_type: e.target.value })}>
                {LIFE_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {typeLabel(t)}
                  </option>
                ))}
              </select>
            </label>
            {ILLUSTRATED.has(form.product_type) && (
              <label>
                <span>Current illustration version</span>
                <input required value={form.illustration_version}
                       onChange={(e) => setForm({ ...form, illustration_version: e.target.value })} />
              </label>
            )}
          </div>
          <div className="row gap">
            <button className="btn btn-primary" disabled={action.busy}>
              {editing ? "Save as new version" : "Add product"}
            </button>
            {editing && (
              <button type="button" className="btn" onClick={() => { setEditing(null); setForm(EMPTY); }}>
                Cancel
              </button>
            )}
          </div>
        </form>
      </Card>
    </div>
  );
}
