import { useState, type FormEvent } from "react";
import type { ActionInfo } from "../../api/types";

interface Props {
  actions: ActionInfo[];
  initial?: { name: string; description: string; actions: string[] };
  nameEditable?: boolean;
  busy?: boolean;
  onSave: (value: { name: string; description: string; actions: string[] }) => void;
  onCancel?: () => void;
}

/** Compose a role from actions (SPEC FR-02). Actions not available to this partner type are shown but disabled. */
export function RoleEditor({ actions, initial, nameEditable = true, busy, onSave, onCancel }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [selected, setSelected] = useState<Set<string>>(new Set(initial?.actions ?? []));
  const areas = [...new Set(actions.map((a) => a.area))];

  const toggle = (code: string) =>
    setSelected((s) => {
      const next = new Set(s);
      if (next.has(code)) next.delete(code);
      else next.add(code);
      return next;
    });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    onSave({ name: name.trim(), description: description.trim(), actions: [...selected].sort() });
  };

  return (
    <form onSubmit={submit} className="role-editor" aria-label="Role editor">
      <div className="form-grid">
        <label>
          <span>Role name</span>
          <input value={name} onChange={(e) => setName(e.target.value)} disabled={!nameEditable} required minLength={2} />
        </label>
        <label>
          <span>Description</span>
          <input value={description} onChange={(e) => setDescription(e.target.value)} maxLength={300} />
        </label>
      </div>
      {areas.map((area) => (
        <fieldset key={area} className="action-group">
          <legend>{area}</legend>
          {actions
            .filter((a) => a.area === area)
            .map((a) => (
              <label key={a.code} className="check" title={a.allowed ? a.code : "Not available to this partner type"}>
                <input
                  type="checkbox"
                  checked={selected.has(a.code)}
                  disabled={!a.allowed}
                  onChange={() => toggle(a.code)}
                />
                {a.label} <span className="muted small mono">{a.spec_id}</span>
              </label>
            ))}
        </fieldset>
      ))}
      <div className="row gap">
        <button className="btn btn-primary" type="submit" disabled={busy || name.trim().length < 2 || selected.size === 0}>
          Save role
        </button>
        {onCancel && (
          <button className="btn" type="button" onClick={onCancel}>
            Cancel
          </button>
        )}
        <span className="small muted">{selected.size} action(s) selected</span>
      </div>
    </form>
  );
}
