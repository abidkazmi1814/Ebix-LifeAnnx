import { useState, type FormEvent } from "react";
import { Card, ErrorBanner, useAction, useLoad } from "@lifeannx/components/ui";
import { useApi, useAuth } from "../../auth";

export function UsersPanel() {
  const api = useApi();
  const { refreshMe } = useAuth();
  const users = useLoad(() => api.users(), [api]);
  const roles = useLoad(() => api.roles(), [api]);
  const units = useLoad(() => api.businessUnits(), [api]);
  const action = useAction();
  const [assigning, setAssigning] = useState<{ userId: string; roleId: string; unitId: string } | null>(null);
  const [form, setForm] = useState({ name: "", email: "", persona: "", home_unit_id: "" });
  const [newKey, setNewKey] = useState<{ name: string; key: string } | null>(null);

  const reload = () => Promise.all([users.reload(), roles.reload(), refreshMe()]);

  const create = (e: FormEvent) => {
    e.preventDefault();
    void action.run(async () => {
      const u = await api.createUser({ ...form, home_unit_id: form.home_unit_id || null });
      setNewKey({ name: u.name, key: u.api_key });
      setForm({ name: "", email: "", persona: "", home_unit_id: "" });
      await reload();
    });
  };

  const assign = () =>
    action.run(async () => {
      if (!assigning) return;
      await api.assignRole(assigning.userId, assigning.roleId, assigning.unitId || null);
      setAssigning(null);
      await reload();
    });

  return (
    <Card title="Users and role assignments" testId="users-panel">
      <ErrorBanner error={users.error ?? action.error} />
      {newKey && (
        <div className="banner banner-info" data-testid="new-key">
          Development key for {newKey.name} (shown once): <code>{newKey.key}</code>
        </div>
      )}
      <div className="table-wrap">
        <table className="table compact" data-testid="users-table">
          <thead>
            <tr>
              <th>User</th>
              <th>Home unit</th>
              <th>Roles</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(users.data ?? []).map((u) => (
              <tr key={u.id}>
                <td>
                  <div className="strong">{u.name}</div>
                  <div className="small muted">
                    {u.persona || "—"} · {u.email}
                  </div>
                </td>
                <td className="small">{u.home_unit_name ?? "—"}</td>
                <td>
                  {u.assignments.length === 0 && <span className="small muted">No roles</span>}
                  {u.assignments.map((a) => (
                    <span key={a.id} className="assignment">
                      {a.role_name} <span className="muted">@ {a.business_unit_name}</span>
                      <button
                        className="link-btn"
                        aria-label={`Remove ${a.role_name} from ${u.name}`}
                        disabled={action.busy}
                        onClick={() =>
                          void action.run(async () => {
                            await api.removeAssignment(u.id, a.id);
                            await reload();
                          })
                        }
                      >
                        ×
                      </button>
                    </span>
                  ))}
                  {assigning?.userId === u.id && (
                    <div className="row gap wrap assign-form">
                      <select
                        aria-label="Role"
                        value={assigning.roleId}
                        onChange={(e) => setAssigning({ ...assigning, roleId: e.target.value })}
                      >
                        {(roles.data ?? []).map((r) => (
                          <option key={r.id} value={r.id}>
                            {r.name}
                          </option>
                        ))}
                      </select>
                      <select
                        aria-label="Business unit"
                        value={assigning.unitId}
                        onChange={(e) => setAssigning({ ...assigning, unitId: e.target.value })}
                      >
                        <option value="">All business units</option>
                        {(units.data ?? []).map((b) => (
                          <option key={b.id} value={b.id}>
                            {b.path}
                          </option>
                        ))}
                      </select>
                      <button className="btn btn-small btn-primary" disabled={action.busy} onClick={() => void assign()}>
                        Assign
                      </button>
                      <button className="btn btn-small" onClick={() => setAssigning(null)}>
                        Cancel
                      </button>
                    </div>
                  )}
                </td>
                <td>
                  {assigning?.userId !== u.id && (
                    <button
                      className="btn btn-small"
                      onClick={() => setAssigning({ userId: u.id, roleId: roles.data?.[0]?.id ?? "", unitId: "" })}
                    >
                      Assign role
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <form onSubmit={create} className="form-grid" aria-label="Add user">
        <label>
          <span>New user name</span>
          <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required minLength={2} />
        </label>
        <label>
          <span>Email</span>
          <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        </label>
        <label>
          <span>Persona</span>
          <input value={form.persona} onChange={(e) => setForm({ ...form, persona: e.target.value })} />
        </label>
        <label>
          <span>Home unit</span>
          <select value={form.home_unit_id} onChange={(e) => setForm({ ...form, home_unit_id: e.target.value })}>
            <option value="">—</option>
            {(units.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.path}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>&nbsp;</span>
          <button className="btn btn-primary" type="submit" disabled={action.busy}>
            Add user
          </button>
        </label>
      </form>
    </Card>
  );
}
