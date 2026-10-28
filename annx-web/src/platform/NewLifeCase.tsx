// New life case (PRD gap assessment, Phase 3: FR-005, FR-006, AC-03). The product comes from the organization's
// life catalogue; the case is created by LifeAnnx's own create logic, then completed in guided steps.
import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth as useLifeAnnxAuth } from "@lifeannx/auth";
import { Card, Empty, ErrorBanner, useAction, useLoad } from "@lifeannx/components/ui";
import { useApi } from "../auth";
import { LIFE_HOME } from "./businesses";

export const typeLabel = (t: string) => t.replace(/_/g, " ").toUpperCase();

export function NewLifeCase() {
  const api = useApi();
  const { me } = useLifeAnnxAuth();
  const navigate = useNavigate();
  const isAdvisor = me?.role === "advisor";
  const products = useLoad(() => api.lifeProducts(), [api]);
  const advisors = useLoad(() => (isAdvisor ? Promise.resolve([]) : api.lifeAdvisors()), [api, isAdvisor]);
  const [product, setProduct] = useState("");
  const [advisor, setAdvisor] = useState("");
  const action = useAction();
  const key = useRef(crypto.randomUUID()); // a double click or retry creates one case

  const create = () =>
    action.run(async () => {
      const out = await api.createLifeCase(
        { product_code: product, ...(isAdvisor ? {} : { advisor_user_id: advisor }) },
        key.current,
      );
      navigate(`${LIFE_HOME}/cases/${out.case_id}/application`);
    });

  const ready = product && (isAdvisor || advisor);
  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>New life case</h1>
          <div className="muted">Choose a product from your organization's catalogue, then complete the application.</div>
        </div>
      </div>
      <ErrorBanner error={products.error ?? advisors.error ?? action.error} />
      <Card title="1. Product" testId="life-products">
        {products.loading && !products.data ? (
          <p className="muted">Loading…</p>
        ) : !products.data?.length ? (
          <Empty>No active life products. Ask your administrator to add one under Products.</Empty>
        ) : (
          <div className="business-cards">
            {products.data.map((p) => (
              <label key={p.id} className={`card choice-card ${product === p.code ? "chosen" : ""}`}>
                <input
                  type="radio"
                  name="product"
                  value={p.code}
                  checked={product === p.code}
                  onChange={() => setProduct(p.code)}
                />
                <span className="strong">{p.name}</span>
                <span className="small muted">
                  {p.carrier_name} · {typeLabel(p.product_type)} · {p.code} v{p.version}
                  {p.illustration_version && <> · illustration {p.illustration_version}</>}
                </span>
              </label>
            ))}
          </div>
        )}
      </Card>
      {!isAdvisor && (
        <Card title="2. Advisor" testId="life-advisor">
          <label className="row gap" htmlFor="life-advisor-select">
            <span>The case belongs to</span>
            <select id="life-advisor-select" value={advisor} onChange={(e) => setAdvisor(e.target.value)}>
              <option value="">Choose an advisor…</option>
              {(advisors.data ?? []).map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </label>
        </Card>
      )}
      <div className="row gap">
        <button className="btn btn-primary" disabled={!ready || action.busy} onClick={() => void create()}>
          {action.busy ? "Creating…" : "Create case and continue"}
        </button>
        <Link className="btn" to={`${LIFE_HOME}/cases`}>
          Cancel
        </Link>
      </div>
    </div>
  );
}
