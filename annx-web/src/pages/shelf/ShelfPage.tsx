import { useState, type FormEvent } from "react";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { Activation, Selection, ShelfEntry, ShelfState } from "../../api/types";
import { useApi, useAuth } from "../../auth";
import { ENVIRONMENTS } from "../products/common";
import { TRANSACTION_TYPES, US_STATES, label } from "./common";

export function ShelfPage() {
  const tabs = [
    { id: "shelf", label: "Products" },
    { id: "preview", label: "Selection preview" },
    { id: "history", label: "Change history" },
  ];
  const [tab, setTab] = useState("shelf");
  const [env, setEnv] = useState("test");

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Product shelf</h1>
          <div className="muted small">
            Switch carrier products on or off per environment, for the whole firm or a business unit (US-13)
          </div>
        </div>
        <label className="row gap">
          <span className="small muted">Environment</span>
          <select aria-label="Environment" value={env} onChange={(e) => setEnv(e.target.value)}>
            {ENVIRONMENTS.map((e) => (
              <option key={e} value={e}>
                {e}
              </option>
            ))}
          </select>
        </label>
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
      {tab === "shelf" && <ShelfPanel env={env} />}
      {tab === "preview" && <PreviewPanel env={env} />}
      {tab === "history" && <HistoryPanel env={env} />}
    </div>
  );
}

function useFirmWide(action: string) {
  const { me } = useAuth();
  return !!me?.grants.some((g) => g.action === action && g.business_unit_id === null);
}

function StateBadge({ state }: { state: string }) {
  return <Badge tone={state === "on" ? "success" : "neutral"}>{state}</Badge>;
}

function ShelfPanel({ env }: { env: string }) {
  const api = useApi();
  const firmWide = useFirmWide("shelf.manage");
  const shelf = useLoad(() => api.shelf(env), [api, env]);
  const action = useAction();
  const [selected, setSelected] = useState<string | null>(null);
  const entry = shelf.data?.products.find((p) => key(p) === selected);

  const change = (p: ShelfEntry, state: ShelfState, unit: string | null = null, note = "") =>
    action.run(async () => {
      await api.setActivation(p.carrier_code, p.carrier_product_code, {
        environment: env,
        business_unit_id: unit,
        state,
        note,
      });
      await shelf.reload();
    });

  return (
    <div className="grid-2">
      <Card
        title={`Carrier products · ${env}`}
        testId="shelf"
        actions={
          <label className="row gap small" title="Prototype default PD-17">
            <input
              type="checkbox"
              aria-label="Switch new products on automatically"
              checked={!!shelf.data?.auto_activate}
              disabled={!firmWide || action.busy || !shelf.data}
              onChange={(e) =>
                void action.run(async () => {
                  await api.setAutoActivate(env, e.target.checked);
                  await shelf.reload();
                })
              }
            />
            Switch new products on automatically
          </label>
        }
      >
        <ErrorBanner error={shelf.error ?? action.error} />
        {!shelf.data?.products.length ? (
          <Empty>No carrier products are available to your firm in {env}.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table compact">
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Carrier</th>
                  <th>Firm-wide</th>
                  <th>Business units</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {shelf.data.products.map((p) => (
                  <tr
                    key={key(p)}
                    className={`clickable ${selected === key(p) ? "selected" : ""}`}
                    onClick={() => setSelected(key(p))}
                    data-testid="shelf-row"
                  >
                    <td>
                      <div className="mono strong">{p.carrier_product_code}</div>
                      <div className="small muted">
                        {p.name} · {p.product_type.toUpperCase()}
                        {p.version && <> · v{p.version}</>}
                      </div>
                    </td>
                    <td className="small">
                      {p.carrier_name}
                      <div>
                        {p.carrier_available ? (
                          <Badge tone="info">available</Badge>
                        ) : (
                          <Badge tone="warning">not offered by carrier</Badge>
                        )}
                      </div>
                    </td>
                    <td>
                      <StateBadge state={p.firm_state} />
                      {p.firm?.mode === "automatic" && <div className="small muted">automatic</div>}
                    </td>
                    <td className="small">
                      {p.units.length === 0 && <span className="muted">follow firm</span>}
                      {p.units.map((u) => (
                        <div key={u.id}>
                          {u.business_unit_name}: <strong>{u.state}</strong>
                        </div>
                      ))}
                    </td>
                    <td onClick={(e) => e.stopPropagation()}>
                      {firmWide && p.firm_state === "off" && p.carrier_available && (
                        <button className="btn btn-small btn-primary" disabled={action.busy} onClick={() => void change(p, "on")}>
                          Switch on
                        </button>
                      )}
                      {firmWide && p.firm_state === "on" && (
                        <button className="btn btn-small" disabled={action.busy} onClick={() => void change(p, "off")}>
                          Switch off
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {entry ? (
        <ShelfDetail key={selected} env={env} entry={entry} busy={action.busy} onChange={change} />
      ) : (
        <Card title="Details">
          <Empty>Select a product to set it per business unit and see its history.</Empty>
        </Card>
      )}
    </div>
  );
}

const key = (p: { carrier_code: string; carrier_product_code: string }) => `${p.carrier_code}/${p.carrier_product_code}`;

function ShelfDetail({
  env,
  entry,
  busy,
  onChange,
}: {
  env: string;
  entry: ShelfEntry;
  busy: boolean;
  onChange: (p: ShelfEntry, state: ShelfState, unit: string | null, note: string) => Promise<unknown>;
}) {
  const api = useApi();
  const units = useLoad(() => api.businessUnits(), [api]);
  const history = useLoad(
    () => api.shelfHistory({ environment: env, carrier: entry.carrier_code, product: entry.carrier_product_code }),
    [api, env, entry],
  );
  const [form, setForm] = useState({ unit: "", state: "off" as ShelfState, note: "" });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void onChange(entry, form.state, form.unit, form.note).then(() => {
      setForm({ ...form, note: "" });
      void history.reload();
    });
  };

  return (
    <Card title={`${entry.carrier_product_code} · ${env}`} testId="shelf-detail">
      <div className="strong">{entry.name}</div>
      <div className="small muted">
        Firm-wide: <StateBadge state={entry.firm_state} />
        {entry.firm && (
          <>
            {" "}
            · {entry.firm.approved_by_name} · {formatDate(entry.firm.approved_at, true)}
          </>
        )}
      </div>

      <h4>Set for a business unit</h4>
      <p className="small muted">
        A business unit follows the nearest setting above it; "inherit" removes the unit's own setting (prototype
        default PD-16).
      </p>
      <form className="form-grid" onSubmit={submit} aria-label="Set for a business unit">
        <label>
          <span>Business unit</span>
          <select required value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })}>
            <option value="">Choose…</option>
            {(units.data ?? [])
              .filter((u) => u.parent_id) // the top unit is the firm-wide setting
              .map((u) => (
                <option key={u.id} value={u.id}>
                  {"· ".repeat(u.depth)}
                  {u.name}
                </option>
              ))}
          </select>
        </label>
        <label>
          <span>Setting</span>
          <select value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value as ShelfState })}>
            <option value="on">on</option>
            <option value="off">off</option>
            <option value="inherit">inherit</option>
          </select>
        </label>
        <label>
          <span>Note</span>
          <input value={form.note} maxLength={300} onChange={(e) => setForm({ ...form, note: e.target.value })} />
        </label>
        <div className="row" style={{ alignItems: "end" }}>
          <button className="btn btn-primary" disabled={busy || !form.unit}>
            Save
          </button>
        </div>
      </form>

      <h4>History</h4>
      <ActivationTable rows={history.data ?? []} />
    </Card>
  );
}

function ActivationTable({ rows, showProduct = false }: { rows: Activation[]; showProduct?: boolean }) {
  if (!rows.length) return <Empty>No changes recorded.</Empty>;
  return (
    <div className="table-wrap">
      <table className="table compact" data-testid="shelf-history">
        <thead>
          <tr>
            <th>Approved</th>
            {showProduct && <th>Product</th>}
            <th>Where</th>
            <th>Setting</th>
            <th>By</th>
            <th>Note</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td className="small">{formatDate(r.approved_at, true)}</td>
              {showProduct && <td className="mono small">{r.carrier_product_code}</td>}
              <td className="small">{r.business_unit_name ?? "Firm-wide"}</td>
              <td>
                <StateBadge state={r.state} />
              </td>
              <td className="small">{r.approved_by_name}</td>
              <td className="small">{r.note}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function HistoryPanel({ env }: { env: string }) {
  const api = useApi();
  const rows = useLoad(() => api.shelfHistory({ environment: env }), [api, env]);
  return (
    <Card title={`Shelf changes · ${env}`} testId="shelf-history-panel">
      <ErrorBanner error={rows.error} />
      <ActivationTable rows={rows.data ?? []} showProduct />
    </Card>
  );
}

function PreviewPanel({ env }: { env: string }) {
  const api = useApi();
  const { me } = useAuth();
  const units = useLoad(() => api.businessUnits(), [api]);
  const [q, setQ] = useState({ unit: me?.home_unit_id ?? "", state: "CA", transaction_type: "new_business" });
  const [result, setResult] = useState<Selection | null>(null);
  const action = useAction();

  const run = (e?: FormEvent) => {
    e?.preventDefault();
    void action.run(async () =>
      setResult(
        await api.productSelection({
          environment: env,
          state: q.state,
          transaction_type: q.transaction_type,
          business_unit_id: q.unit || undefined,
        }),
      ),
    );
  };

  return (
    <Card title="What a rep is offered (US-04)" testId="selection-preview">
      <p className="small muted">
        A product is offered only when it is switched on for the environment and the rep's business unit, the carrier
        profile allows the state and transaction type, and the firm's restrictions allow it (BR-TXN-01).
      </p>
      <form className="form-grid" onSubmit={run} aria-label="Selection preview">
        <label>
          <span>Business unit</span>
          <select required value={q.unit} onChange={(e) => setQ({ ...q, unit: e.target.value })}>
            <option value="">Choose…</option>
            {(units.data ?? []).map((u) => (
              <option key={u.id} value={u.id}>
                {"· ".repeat(u.depth)}
                {u.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>State</span>
          <select value={q.state} onChange={(e) => setQ({ ...q, state: e.target.value })}>
            {US_STATES.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label>
          <span>Transaction type</span>
          <select value={q.transaction_type} onChange={(e) => setQ({ ...q, transaction_type: e.target.value })}>
            {TRANSACTION_TYPES.map((t) => (
              <option key={t} value={t}>
                {label(t)}
              </option>
            ))}
          </select>
        </label>
        <div className="row" style={{ alignItems: "end" }}>
          <button className="btn btn-primary" disabled={action.busy || !q.unit}>
            Show products
          </button>
        </div>
      </form>
      <ErrorBanner error={action.error} />
      {result && <SelectionResult selection={result} />}
    </Card>
  );
}

export function SelectionResult({ selection }: { selection: Selection }) {
  const offered = selection.products.filter((p) => p.offered);
  const withheld = selection.products.filter((p) => !p.offered);
  return (
    <div data-testid="selection-result">
      <h4>
        Offered to {selection.business_unit_name} · {selection.state} · {label(selection.transaction_type)} (
        {offered.length})
      </h4>
      {offered.length === 0 ? (
        <Empty>No product can be offered.</Empty>
      ) : (
        <ul className="plain">
          {offered.map((p) => (
            <li key={p.carrier_product_code} data-testid="offered">
              <Badge tone="success">offered</Badge> <span className="mono strong">{p.carrier_product_code}</span>{" "}
              <span className="small muted">
                {p.name} · {p.carrier_name}
              </span>
            </li>
          ))}
        </ul>
      )}
      {withheld.length > 0 && (
        <>
          <h4>Not offered ({withheld.length})</h4>
          <ul className="plain">
            {withheld.map((p) => (
              <li key={p.carrier_product_code} data-testid="withheld">
                <span className="mono strong">{p.carrier_product_code}</span>{" "}
                <span className="small muted">{p.name}</span>
                <ul className="error-list">
                  {p.reasons.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
