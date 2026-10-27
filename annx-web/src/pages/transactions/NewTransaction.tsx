import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Badge, Card, Empty, ErrorBanner, useAction, useLoad } from "@lifeannx/components/ui";
import { useApi, useAuth } from "../../auth";
import { US_STATES } from "../shelf/common";

/** Step 4.1: choose state and transaction type, then a product the rep may sell (US-04). */
export function NewTransaction() {
  const api = useApi();
  const { me } = useAuth();
  const navigate = useNavigate();
  const [state, setState] = useState("CA");
  const key = useRef(crypto.randomUUID()); // one key per visit: a double click creates one transaction (EX-12)
  const options = useLoad(
    () => api.productSelection({ environment: "test", state, transaction_type: "new_business" }),
    [api, state],
  );
  const action = useAction();
  const offered = options.data?.products.filter((p) => p.offered) ?? [];
  const withheld = options.data?.products.filter((p) => !p.offered) ?? [];

  const start = (carrier: string, product: string) =>
    action.run(async () => {
      const tx = await api.createTransaction({ state, carrier_code: carrier, product_code: product }, key.current);
      navigate(`/transactions/${tx.id}`);
    });

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>New application</h1>
          <div className="muted small">
            {me?.home_unit_name} · only products switched on for your business unit and allowed by the carrier and your
            firm's restrictions are listed
          </div>
        </div>
      </div>
      <Card title="State and transaction type">
        <div className="form-grid">
          <label>
            <span>State of application</span>
            <select aria-label="State" value={state} onChange={(e) => setState(e.target.value)}>
              {US_STATES.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label>
            <span>Transaction type</span>
            <select aria-label="Transaction type" value="new_business" disabled>
              <option value="new_business">new business</option>
            </select>
            <span className="small muted">Additional premiums come in Phase 2</span>
          </label>
        </div>
      </Card>
      <Card title={`Products you can offer in ${state}`} testId="offered-products">
        <ErrorBanner error={options.error ?? action.error} />
        {options.data && offered.length === 0 && <Empty>No product can be offered in {state}.</Empty>}
        <ul className="role-list">
          {offered.map((p) => (
            <li key={p.carrier_product_code} className="row between wrap">
              <div>
                <span className="mono strong">{p.carrier_product_code}</span> {p.name}
                <div className="small muted">
                  {p.carrier_name} · {p.product_type.toUpperCase()} · v{p.version}
                </div>
              </div>
              <button
                className="btn btn-primary"
                disabled={action.busy}
                onClick={() => void start(p.carrier_code, p.carrier_product_code)}
              >
                Start application
              </button>
            </li>
          ))}
        </ul>
        {withheld.length > 0 && (
          <details>
            <summary className="small muted">Not available ({withheld.length})</summary>
            <ul className="plain small">
              {withheld.map((p) => (
                <li key={p.carrier_product_code}>
                  <Badge tone="neutral">{p.carrier_product_code}</Badge> {p.reasons.join("; ")}
                </li>
              ))}
            </ul>
          </details>
        )}
      </Card>
    </div>
  );
}
