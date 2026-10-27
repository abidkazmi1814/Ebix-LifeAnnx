import { useState } from "react";
import { Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import { useApi, useAuth } from "../../auth";
import { ENVIRONMENTS, ErrorList, ProfileBadge, StatusHistory, productActions } from "./common";

export function ProductProfilesPanel() {
  const api = useApi();
  const [env, setEnv] = useState<string>("test");
  const list = useLoad(() => api.productProfiles(env || undefined), [api, env]);
  const [selected, setSelected] = useState<string | null>(null);

  return (
    <div className="grid-2">
      <Card
        title="Product profiles"
        testId="product-profiles"
        actions={
          <select aria-label="Environment" value={env} onChange={(e) => setEnv(e.target.value)}>
            <option value="">All environments</option>
            {ENVIRONMENTS.map((e) => (
              <option key={e} value={e}>
                {e}
              </option>
            ))}
          </select>
        }
      >
        <ErrorBanner error={list.error} />
        {!list.data?.length ? (
          <Empty>No product profiles in this environment.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table compact">
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Version</th>
                  <th>Env</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {list.data.map((p) => (
                  <tr
                    key={p.id}
                    className={`clickable ${selected === p.id ? "selected" : ""}`}
                    onClick={() => setSelected(p.id)}
                  >
                    <td>
                      <div className="mono strong">{p.carrier_product_code}</div>
                      <div className="small muted">
                        {p.name} · {p.product_type.toUpperCase()}
                      </div>
                    </td>
                    <td className="mono small">{p.version}</td>
                    <td className="small">{p.environment}</td>
                    <td>
                      <ProfileBadge status={p.status} />
                      {p.status === "scheduled" && p.scheduled_activation && (
                        <div className="small muted">from {formatDate(p.scheduled_activation)}</div>
                      )}
                      {p.blocking_profiles.length > 0 && <div className="small warn-text">blocked</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {selected ? (
        <ProductDetail key={selected} id={selected} onChanged={() => void list.reload()} />
      ) : (
        <Card title="Details">
          <Empty>Select a product profile.</Empty>
        </Card>
      )}
    </div>
  );
}

function ProductDetail({ id, onChanged }: { id: string; onChanged: () => void }) {
  const api = useApi();
  const { can } = useAuth();
  const detail = useLoad(() => api.productProfile(id), [api, id]);
  const action = useAction();
  const [date, setDate] = useState("");
  const p = detail.data;

  const act = (fn: () => Promise<unknown>) =>
    action.run(async () => {
      await fn();
      await detail.reload();
      onChanged();
    });

  if (!p) return <Card title="Details">{detail.error ? <ErrorBanner error={detail.error} /> : <p>Loading…</p>}</Card>;
  const allowed = productActions(p.status, p.environment);
  const d = p.definition;

  return (
    <Card title={`${p.carrier_product_code} v${p.version}`} testId="product-detail">
      <div className="row between wrap">
        <div>
          <div className="strong">{p.name}</div>
          <div className="small muted">
            {p.product_type.toUpperCase()} · {p.environment}
            {p.promoted_from_id && " · promoted"}
          </div>
        </div>
        <ProfileBadge status={p.status} />
      </div>
      <ErrorBanner error={action.error} />

      {p.blocking_profiles.length > 0 && (
        <div className="banner banner-warning" data-testid="blocking">
          Not active: it needs an active linked distributor profile. Blocking:{" "}
          {p.blocking_profiles.map((b) => `${b.code} v${b.version} (${b.status}, ${b.distributor_partner_code})`).join(", ")}
        </div>
      )}
      <ErrorList errors={p.validation_errors} />

      {can("profile.activate") && (allowed.activate || allowed.retire) && (
        <div className="row gap wrap action-bar">
          {allowed.activate && (
            <>
              <button className="btn btn-primary" disabled={action.busy} onClick={() => void act(() => api.activateProduct(p.id))}>
                Activate now
              </button>
              <input type="date" aria-label="Activation date" value={date} onChange={(e) => setDate(e.target.value)} />
              <button
                className="btn"
                disabled={action.busy || !date}
                onClick={() => void act(() => api.activateProduct(p.id, date))}
              >
                Schedule
              </button>
            </>
          )}
          {allowed.retire && (
            <button className="btn btn-danger" disabled={action.busy} onClick={() => void act(() => api.retireProduct(p.id))}>
              Retire
            </button>
          )}
          {allowed.promote && can("profile.promote") && (
            <button className="btn" disabled={action.busy} onClick={() => void act(() => api.promoteProduct(p.id))}>
              Promote to next environment
            </button>
          )}
        </div>
      )}

      {d && (
        <dl className="facts">
          <div>
            <dt>Issue ages</dt>
            <dd>
              {d.issue_age.min}–{d.issue_age.max}
            </dd>
          </div>
          <div>
            <dt>Premium</dt>
            <dd>
              ${d.premium.min.toLocaleString()}–${d.premium.max.toLocaleString()}
            </dd>
          </div>
          <div>
            <dt>Surrender period</dt>
            <dd>{d.surrender_period_years} yrs</dd>
          </div>
          <div>
            <dt>States</dt>
            <dd>{d.states_available.length}</dd>
          </div>
        </dl>
      )}

      <h4>Distributor profiles</h4>
      <ul className="plain">
        {p.distributor_profiles.map((b) => (
          <li key={b.id}>
            <span className="mono">
              {b.code} v{b.version}
            </span>{" "}
            <span className="small muted">{b.distributor_partner_code}</span> <ProfileBadge status={b.status} />
          </li>
        ))}
      </ul>

      {d.rules.length > 0 && (
        <>
          <h4>Carrier product rules ({d.rules.length})</h4>
          <ul className="plain small">
            {d.rules.map((r) => (
              <li key={r.code}>
                <span className="mono strong">{r.code}</span> <span className="muted">{r.severity}</span> — {r.message}
              </li>
            ))}
          </ul>
        </>
      )}

      <h4>Status history</h4>
      <StatusHistory history={p.history} />
    </Card>
  );
}

