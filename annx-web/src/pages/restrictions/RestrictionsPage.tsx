import { useState, type FormEvent } from "react";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { EffectiveView, RestrictionCatalog, RestrictionInput, RestrictionSummary } from "../../api/types";
import { useApi } from "../../auth";
import { US_STATES, describeValues, label } from "../shelf/common";

const today = () => new Date().toISOString().slice(0, 10);

const STATUS_TONE: Record<string, string> = {
  in_force: "success",
  scheduled: "info",
  change_scheduled: "warning",
  ended: "neutral",
};

export function RestrictionsPage() {
  const api = useApi();
  const [tab, setTab] = useState("list");
  const action = useAction();

  const exportCsv = () =>
    action.run(async () => {
      const csv = await api.exportRestrictions();
      const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `restrictions-${today()}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    });

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Restrictions</h1>
          <div className="muted small">
            Firm limits at availability, cross-product, carrier and product level; every change is a new version with
            an effective date (US-14)
          </div>
        </div>
        <button className="btn" disabled={action.busy} onClick={() => void exportCsv()}>
          Export history (CSV)
        </button>
      </div>
      <ErrorBanner error={action.error} />
      <div className="tabs" role="tablist">
        {[
          { id: "list", label: "Restrictions" },
          { id: "effective", label: "Effective rule" },
        ].map((t) => (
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
      {tab === "list" ? <RestrictionsPanel /> : <EffectivePanel />}
    </div>
  );
}

const target = (r: { target_carrier_code: string | null; target_product_code: string | null }) =>
  r.target_product_code
    ? `${r.target_carrier_code} ${r.target_product_code}`
    : (r.target_carrier_code ?? "all products");

function RestrictionsPanel() {
  const api = useApi();
  const list = useLoad(() => api.restrictions(), [api]);
  const catalog = useLoad(() => api.restrictionCatalog(), [api]);
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const current = list.data?.find((r) => r.series_id === selected);

  return (
    <div className="grid-2">
      <Card
        title="Restrictions"
        testId="restrictions"
        actions={
          <button className="btn btn-small btn-primary" onClick={() => setCreating(true)}>
            New restriction
          </button>
        }
      >
        <ErrorBanner error={list.error} />
        {!list.data?.length ? (
          <Empty>No restrictions yet.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table compact">
              <thead>
                <tr>
                  <th>Restriction</th>
                  <th>Level · applies to</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {list.data.map((r) => (
                  <tr
                    key={r.series_id}
                    className={`clickable ${selected === r.series_id ? "selected" : ""}`}
                    onClick={() => {
                      setSelected(r.series_id);
                      setCreating(false);
                    }}
                    data-testid="restriction-row"
                  >
                    <td>
                      <div className="strong">{r.name}</div>
                      <div className="small muted">{describeValues(r.restriction_type, r.values)}</div>
                    </td>
                    <td className="small">
                      {label(r.level)}
                      <div className="muted">{target(r)}</div>
                    </td>
                    <td>
                      <RestrictionStatus r={r} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {creating && catalog.data ? (
        <CreateRestriction
          catalog={catalog.data}
          onDone={(seriesId) => {
            setCreating(false);
            setSelected(seriesId);
            void list.reload();
          }}
        />
      ) : current && catalog.data ? (
        <RestrictionDetail key={current.series_id + current.versions} r={current} catalog={catalog.data} onChanged={() => void list.reload()} />
      ) : (
        <Card title="Details">
          <Empty>Select a restriction, or create one.</Empty>
        </Card>
      )}
    </div>
  );
}

function RestrictionStatus({ r }: { r: RestrictionSummary }) {
  return (
    <>
      <Badge tone={STATUS_TONE[r.status] ?? "neutral"}>{label(r.status)}</Badge>
      <div className="small muted">
        v{r.version} from {formatDate(r.effective_date)}
      </div>
    </>
  );
}

function CreateRestriction({ catalog, onDone }: { catalog: RestrictionCatalog; onDone: (seriesId: string) => void }) {
  const api = useApi();
  const action = useAction();
  const [form, setForm] = useState<RestrictionInput>({
    name: "",
    level: "cross_product",
    restriction_type: "ages",
    target_carrier_code: null,
    target_product_code: null,
    values: defaultValues("ages"),
    effective_date: today(),
    note: "",
  });
  const types = catalog.types.filter((t) => (form.level === "availability") === (t === "availability"));

  const setLevel = (level: string) => {
    const type = level === "availability" ? "availability" : form.restriction_type === "availability" ? "ages" : form.restriction_type;
    setForm({
      ...form,
      level,
      restriction_type: type,
      values: type === form.restriction_type ? form.values : defaultValues(type),
      target_carrier_code: level === "cross_product" ? null : form.target_carrier_code,
      target_product_code: level === "product" || level === "availability" ? form.target_product_code : null,
    });
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void action.run(async () => {
      const r = await api.createRestriction(form);
      onDone(r.series_id);
    });
  };

  return (
    <Card title="New restriction" testId="create-restriction">
      <ErrorBanner error={action.error} />
      <form onSubmit={submit} aria-label="New restriction">
        <div className="form-grid">
          <label>
            <span>Name</span>
            <input required minLength={2} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </label>
          <label>
            <span>Level</span>
            <select value={form.level} onChange={(e) => setLevel(e.target.value)}>
              {catalog.levels.map((l) => (
                <option key={l} value={l}>
                  {label(l)}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Type</span>
            <select
              value={form.restriction_type}
              onChange={(e) => setForm({ ...form, restriction_type: e.target.value, values: defaultValues(e.target.value) })}
            >
              {types.map((t) => (
                <option key={t} value={t}>
                  {label(t)}
                </option>
              ))}
            </select>
          </label>
          {form.level !== "cross_product" && (
            <label>
              <span>Carrier code{form.level === "availability" && " (optional)"}</span>
              <input
                placeholder="EAC01"
                required={form.level !== "availability"}
                value={form.target_carrier_code ?? ""}
                onChange={(e) => setForm({ ...form, target_carrier_code: e.target.value.trim() || null })}
              />
            </label>
          )}
          {(form.level === "product" || form.level === "availability") && (
            <label>
              <span>Product code{form.level === "availability" && " (optional)"}</span>
              <input
                placeholder="EAC-FIA-10"
                required={form.level === "product"}
                value={form.target_product_code ?? ""}
                onChange={(e) => setForm({ ...form, target_product_code: e.target.value.trim() || null })}
              />
            </label>
          )}
          <label>
            <span>Effective date</span>
            <input
              type="date"
              required
              min={today()}
              value={form.effective_date}
              onChange={(e) => setForm({ ...form, effective_date: e.target.value })}
            />
          </label>
          <label>
            <span>Note</span>
            <input maxLength={300} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
          </label>
        </div>
        <ValuesEditor
          type={form.restriction_type}
          catalog={catalog}
          values={form.values}
          onChange={(values) => setForm({ ...form, values })}
        />
        <div className="row gap action-bar">
          <button className="btn btn-primary" disabled={action.busy}>
            Save restriction
          </button>
        </div>
      </form>
    </Card>
  );
}

export function defaultValues(type: string): Record<string, unknown> {
  switch (type) {
    case "availability":
      return { transaction_types: ["new_business"], states: [] };
    case "ages":
      return { party: "owner", max: 85 };
    case "riders":
    case "programs":
      return { excluded: [] };
    case "e_signature":
      return { allowed: false };
    default:
      return { allowed: [] };
  }
}

function ValuesEditor({
  type,
  catalog,
  values,
  onChange,
}: {
  type: string;
  catalog: RestrictionCatalog;
  values: Record<string, unknown>;
  onChange: (v: Record<string, unknown>) => void;
}) {
  const list = (key: string) => (values[key] as string[] | undefined) ?? [];
  const toggle = (key: string, item: string, on: boolean) =>
    onChange({ ...values, [key]: on ? [...list(key), item] : list(key).filter((x) => x !== item) });
  const checks = (key: string, items: string[]) => (
    <div className="badges">
      {items.map((i) => (
        <label key={i} className="assignment">
          <input type="checkbox" checked={list(key).includes(i)} onChange={(e) => toggle(key, i, e.target.checked)} />{" "}
          {label(i)}
        </label>
      ))}
    </div>
  );
  const choices: Record<string, string[]> = {
    owner_type: catalog.owner_types,
    plan: catalog.plan_types,
    payment: catalog.payment_methods,
  };

  return (
    <fieldset className="action-group" data-testid="values-editor">
      <legend>Values</legend>
      {type === "availability" && (
        <>
          <div className="small muted">Block these transaction types…</div>
          {checks("transaction_types", catalog.transaction_types)}
          <label className="small">
            <span>…in these states (comma-separated)</span>
            <input
              value={list("states").join(", ")}
              onChange={(e) =>
                onChange({ ...values, states: e.target.value.toUpperCase().split(/[\s,]+/).filter(Boolean) })
              }
            />
          </label>
          <label className="small">
            <input
              type="checkbox"
              checked={list("states").length === US_STATES.length}
              onChange={(e) => onChange({ ...values, states: e.target.checked ? [...US_STATES] : [] })}
            />{" "}
            all states
          </label>
        </>
      )}
      {choices[type] && (
        <>
          <div className="small muted">Allowed</div>
          {checks("allowed", choices[type])}
        </>
      )}
      {type === "ages" && (
        <div className="form-grid">
          <label>
            <span>Party</span>
            <select value={String(values.party)} onChange={(e) => onChange({ ...values, party: e.target.value })}>
              <option value="owner">owner</option>
              <option value="annuitant">annuitant</option>
            </select>
          </label>
          {(["min", "max"] as const).map((k) => (
            <label key={k}>
              <span>{k === "min" ? "Minimum age" : "Maximum age"}</span>
              <input
                type="number"
                min={0}
                max={120}
                value={values[k] === undefined ? "" : String(values[k])}
                onChange={(e) => {
                  const next = { ...values };
                  if (e.target.value === "") delete next[k];
                  else next[k] = Number(e.target.value);
                  onChange(next);
                }}
              />
            </label>
          ))}
        </div>
      )}
      {(type === "riders" || type === "programs") && (
        <label className="small">
          <span>Excluded {type} (comma-separated)</span>
          <input
            value={list("excluded").join(", ")}
            onChange={(e) =>
              onChange({ ...values, excluded: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })
            }
          />
        </label>
      )}
      {type === "e_signature" && (
        <label className="small">
          <input
            type="checkbox"
            checked={!!values.allowed}
            onChange={(e) => onChange({ ...values, allowed: e.target.checked })}
          />{" "}
          e-signature allowed
        </label>
      )}
    </fieldset>
  );
}

function RestrictionDetail({
  r,
  catalog,
  onChanged,
}: {
  r: RestrictionSummary;
  catalog: RestrictionCatalog;
  onChanged: () => void;
}) {
  const api = useApi();
  const history = useLoad(() => api.restrictionHistory(r.series_id), [api, r.series_id]);
  const action = useAction();
  const [values, setValues] = useState(r.values);
  const [date, setDate] = useState(today());
  const [note, setNote] = useState("");

  const act = (fn: () => Promise<unknown>) =>
    action.run(async () => {
      await fn();
      setNote("");
      onChanged();
    });

  return (
    <Card title={r.name} testId="restriction-detail">
      <div className="row between wrap">
        <div className="small">
          {label(r.level)} · {label(r.restriction_type)} · {target(r)}
        </div>
        <RestrictionStatus r={r} />
      </div>
      <ErrorBanner error={action.error} />

      {!r.ended && (
        <>
          <h4>Change (adds a version)</h4>
          <ValuesEditor type={r.restriction_type} catalog={catalog} values={values} onChange={setValues} />
          <div className="row gap wrap action-bar">
            <input type="date" aria-label="Effective date" min={today()} value={date} onChange={(e) => setDate(e.target.value)} />
            <input aria-label="Note" placeholder="Reason" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
            <button
              className="btn btn-primary"
              disabled={action.busy}
              onClick={() => void act(() => api.changeRestriction(r.series_id, { values, effective_date: date, note }))}
            >
              Save new version
            </button>
            <button
              className="btn btn-danger"
              disabled={action.busy}
              onClick={() => void act(() => api.endRestriction(r.series_id, { effective_date: date, note }))}
            >
              End from this date
            </button>
          </div>
        </>
      )}

      <h4>History</h4>
      <ErrorBanner error={history.error} />
      <div className="table-wrap">
        <table className="table compact" data-testid="restriction-history">
          <thead>
            <tr>
              <th>Version</th>
              <th>Effective</th>
              <th>Values</th>
              <th>By</th>
            </tr>
          </thead>
          <tbody>
            {(history.data ?? []).map((v) => (
              <tr key={v.id}>
                <td className="mono">v{v.version}</td>
                <td className="small">{formatDate(v.effective_date)}</td>
                <td className="small">
                  {v.ended ? <Badge tone="neutral">ended</Badge> : describeValues(v.restriction_type, v.values)}
                  {v.note && <div className="muted">{v.note}</div>}
                </td>
                <td className="small">
                  {v.created_by_name}
                  <div className="muted">{formatDate(v.created_at, true)}</div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function EffectivePanel() {
  const api = useApi();
  const [q, setQ] = useState({ carrier: "EAC01", product: "EAC-FIA-10", on: today() });
  const [view, setView] = useState<EffectiveView | null>(null);
  const action = useAction();

  const run = (e?: FormEvent) => {
    e?.preventDefault();
    void action.run(async () =>
      setView(await api.effectiveRestrictions({ carrier: q.carrier || undefined, product: q.product || undefined, on: q.on })),
    );
  };

  return (
    <Card title="Effective rule with inherited levels" testId="effective-panel">
      <p className="small muted">
        Every restriction in force applies; where levels differ the most restrictive value wins (prototype default
        PD-04). Leave the product empty to see what applies to every product.
      </p>
      <form className="form-grid" onSubmit={run} aria-label="Effective rule">
        <label>
          <span>Carrier code</span>
          <input value={q.carrier} onChange={(e) => setQ({ ...q, carrier: e.target.value.trim() })} />
        </label>
        <label>
          <span>Product code</span>
          <input value={q.product} onChange={(e) => setQ({ ...q, product: e.target.value.trim() })} />
        </label>
        <label>
          <span>On date</span>
          <input type="date" required value={q.on} onChange={(e) => setQ({ ...q, on: e.target.value })} />
        </label>
        <div className="row" style={{ alignItems: "end" }}>
          <button className="btn btn-primary" disabled={action.busy}>
            Show effective rule
          </button>
        </div>
      </form>
      <ErrorBanner error={action.error} />
      {view && <EffectiveRules view={view} />}
    </Card>
  );
}

export function EffectiveRules({ view }: { view: EffectiveView }) {
  if (!view.rules.length) return <Empty>No restriction applies on this date.</Empty>;
  return (
    <div className="table-wrap">
      <table className="table compact" data-testid="effective-rules">
        <thead>
          <tr>
            <th>Type</th>
            <th>Effective value</th>
            <th>From levels</th>
          </tr>
        </thead>
        <tbody>
          {view.rules.map((rule) => (
            <tr key={`${rule.restriction_type}-${rule.party ?? ""}`} data-testid="effective-rule">
              <td className="strong">{label(rule.restriction_type)}</td>
              <td>
                {rule.restriction_type === "availability"
                  ? `${rule.sources.length} block(s)`
                  : describeValues(rule.restriction_type, rule.value)}
                {rule.conflict && <div className="warn-text small">{rule.conflict}</div>}
              </td>
              <td className="small">
                <ul className="plain">
                  {rule.sources.map((s) => (
                    <li key={s.id}>
                      <Badge tone="info">{label(s.level)}</Badge> {s.name}:{" "}
                      <span className="muted">{describeValues(s.restriction_type, s.values)}</span>
                    </li>
                  ))}
                </ul>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
