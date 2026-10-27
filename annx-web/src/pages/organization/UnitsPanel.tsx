import { useState, type FormEvent } from "react";
import { Card, ErrorBanner, useAction, useLoad } from "@lifeannx/components/ui";
import type { BusinessUnit } from "../../api/types";
import { useApi } from "../../auth";

export function UnitsPanel() {
  const api = useApi();
  const units = useLoad(() => api.businessUnits(), [api]);
  const action = useAction();
  const [form, setForm] = useState({ name: "", code: "", parent_id: "" });
  const [editing, setEditing] = useState<{ id: string; name: string; parent_id: string } | null>(null);

  const list = units.data ?? [];
  const parentId = form.parent_id || list[0]?.id || "";

  const add = (e: FormEvent) => {
    e.preventDefault();
    void action.run(async () => {
      await api.createBusinessUnit({ name: form.name, code: form.code.toUpperCase(), parent_id: parentId });
      setForm({ name: "", code: "", parent_id: "" });
      await units.reload();
    });
  };

  const save = (u: BusinessUnit) =>
    action.run(async () => {
      if (!editing) return;
      await api.updateBusinessUnit(u.id, {
        name: editing.name !== u.name ? editing.name : undefined,
        parent_id: editing.parent_id !== (u.parent_id ?? "") ? editing.parent_id : undefined,
      });
      setEditing(null);
      await units.reload();
    });

  return (
    <Card title="Business units" testId="units-panel">
      <p className="small muted">
        Unlimited levels (SPEC FR-02). A role held in a unit applies to that unit and every unit below it.
      </p>
      <ErrorBanner error={units.error ?? action.error} />
      <table className="table compact" data-testid="units-table">
        <thead>
          <tr>
            <th>Unit</th>
            <th>Code</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {list.map((u) =>
            editing?.id === u.id ? (
              <tr key={u.id}>
                <td colSpan={2}>
                  <div className="form-grid">
                    <label>
                      <span>Name</span>
                      <input value={editing.name} onChange={(e) => setEditing({ ...editing, name: e.target.value })} />
                    </label>
                    {u.parent_id && (
                      <label>
                        <span>Parent</span>
                        <select
                          value={editing.parent_id}
                          onChange={(e) => setEditing({ ...editing, parent_id: e.target.value })}
                        >
                          {list
                            .filter((p) => p.id !== u.id)
                            .map((p) => (
                              <option key={p.id} value={p.id}>
                                {p.path}
                              </option>
                            ))}
                        </select>
                      </label>
                    )}
                  </div>
                </td>
                <td className="row gap">
                  <button className="btn btn-small btn-primary" disabled={action.busy} onClick={() => save(u)}>
                    Save
                  </button>
                  <button className="btn btn-small" onClick={() => setEditing(null)}>
                    Cancel
                  </button>
                </td>
              </tr>
            ) : (
              <tr key={u.id}>
                <td>
                  <span style={{ paddingLeft: u.depth * 20 }} className={u.depth === 0 ? "strong" : ""}>
                    {u.depth > 0 && <span className="muted">└ </span>}
                    {u.name}
                  </span>
                </td>
                <td className="mono small">{u.code}</td>
                <td>
                  <button
                    className="btn btn-small"
                    onClick={() => setEditing({ id: u.id, name: u.name, parent_id: u.parent_id ?? "" })}
                  >
                    Edit
                  </button>
                </td>
              </tr>
            ),
          )}
        </tbody>
      </table>
      <form onSubmit={add} className="form-grid" aria-label="Add business unit">
        <label>
          <span>New unit name</span>
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required minLength={2} />
        </label>
        <label>
          <span>Code</span>
          <input
            value={form.code}
            onChange={(e) => setForm({ ...form, code: e.target.value })}
            required
            pattern={"[A-Za-z0-9][A-Za-z0-9_\\-]{0,31}"}
            title="Letters, digits, - or _"
          />
        </label>
        <label>
          <span>Parent</span>
          <select value={parentId} onChange={(e) => setForm({ ...form, parent_id: e.target.value })}>
            {list.map((p) => (
              <option key={p.id} value={p.id}>
                {p.path}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>&nbsp;</span>
          <button className="btn btn-primary" type="submit" disabled={action.busy || !form.name || !form.code}>
            Add unit
          </button>
        </label>
      </form>
    </Card>
  );
}
