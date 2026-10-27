import { useState } from "react";
import { Badge, Card, Empty, ErrorBanner, useAction, useLoad } from "@lifeannx/components/ui";
import { useApi, useAuth } from "../../auth";
import { RoleEditor } from "./RoleEditor";

export function RolesPanel() {
  const api = useApi();
  const { refreshMe } = useAuth();
  const roles = useLoad(() => api.roles(), [api]);
  const actions = useLoad(() => api.actions(), [api]);
  const action = useAction();
  const [mode, setMode] = useState<"list" | "new" | string>("list"); // string = editing role id
  const labels = Object.fromEntries((actions.data ?? []).map((a) => [a.code, a.label]));

  const done = async () => {
    setMode("list");
    await Promise.all([roles.reload(), refreshMe()]);
  };

  return (
    <Card
      title="Roles"
      testId="roles-panel"
      actions={
        mode === "list" && (
          <button className="btn btn-primary btn-small" onClick={() => setMode("new")}>
            New role
          </button>
        )
      }
    >
      <p className="small muted">Roles are composed of actions (SPEC FR-02). Changes apply on the user's next request.</p>
      <ErrorBanner error={roles.error ?? actions.error ?? action.error} />
      {mode === "new" && actions.data && (
        <RoleEditor
          actions={actions.data}
          busy={action.busy}
          onCancel={() => setMode("list")}
          onSave={(v) => void action.run(async () => {
            await api.createRole(v);
            await done();
          })}
        />
      )}
      {!roles.data?.length && <Empty>No roles.</Empty>}
      <ul className="role-list">
        {(roles.data ?? []).map((r) =>
          mode === r.id && actions.data ? (
            <li key={r.id}>
              <RoleEditor
                actions={actions.data}
                initial={r}
                nameEditable={false}
                busy={action.busy}
                onCancel={() => setMode("list")}
                onSave={(v) => void action.run(async () => {
                  await api.updateRole(r.id, { description: v.description, actions: v.actions });
                  await done();
                })}
              />
            </li>
          ) : (
            <li key={r.id} data-testid="role-row">
              <div className="row between">
                <div>
                  <span className="strong">{r.name}</span>{" "}
                  <span className="small muted">
                    {r.assignments} assignment{r.assignments === 1 ? "" : "s"}
                  </span>
                  <div className="small muted">{r.description}</div>
                </div>
                {mode === "list" && (
                  <button className="btn btn-small" onClick={() => setMode(r.id)}>
                    Edit
                  </button>
                )}
              </div>
              <div className="badges">
                {r.actions.map((a) => (
                  <Badge key={a} tone="neutral">
                    {labels[a] ?? a}
                  </Badge>
                ))}
              </div>
            </li>
          ),
        )}
      </ul>
    </Card>
  );
}
