/* eslint-disable @typescript-eslint/no-explicit-any */
// Guided life application (PRD gap assessment, Phase 3: FR-007, FR-008, FR-009, AC-05, AC-06). Each step saves its
// sections on the server, checked for formats; completeness is judged by the LifeAnnx readiness check on the case.
import { useEffect, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "@lifeannx/api/client";
import { useApi as useLifeAnnxApi } from "@lifeannx/auth";
import { Card, ErrorBanner, StatusBadge, useAction, useLoad } from "@lifeannx/components/ui";
import { useApi } from "../auth";
import { LIFE_HOME } from "./businesses";
import { typeLabel } from "./NewLifeCase";

// Provisional (PD-28): the two questions the LifeAnnx sample case uses. The official question set is the product
// owner's (PRD open question 4, field inventory).
export const HEALTH_QUESTIONS = [
  { id: "H1", text: "Tobacco or nicotine use in the last 12 months?" },
  { id: "H4", text: "Treated for a heart condition in the last 10 years?" },
];
const ILLUSTRATED = new Set(["ul", "iul", "vul"]);

interface Step {
  id: string;
  label: string;
  sections: string[];
}
export const STEPS: Step[] = [
  { id: "insured", label: "Insured and owner", sections: ["insured", "owner"] },
  { id: "policy", label: "Policy and payment", sections: ["application", "payment"] },
  { id: "beneficiaries", label: "Beneficiaries", sections: ["beneficiaries"] },
  { id: "health", label: "Health", sections: ["health"] },
  { id: "producer", label: "Producer and replacement", sections: ["producer", "replacement"] },
  { id: "signatures", label: "Signatures and forms", sections: ["signatures", "forms"] },
  { id: "review", label: "Review", sections: [] },
];

type Data = Record<string, any>;
const pick = (data: Data, sections: string[]) => JSON.stringify(sections.map((s) => data[s] ?? null));
/** Drop empty strings and empty optional numbers so they are saved as "not entered". */
function clean(v: any): any {
  if (Array.isArray(v)) return v.map(clean);
  if (v && typeof v === "object") {
    const out: Data = {};
    for (const [k, x] of Object.entries(v)) if (x !== "" && x !== null && x !== undefined) out[k] = clean(x);
    return out;
  }
  return v;
}

export function LifeApplication() {
  const { caseId = "" } = useParams();
  const lifeApi = useLifeAnnxApi();
  const api = useApi();
  const loaded = useLoad(() => lifeApi.getCase(caseId), [lifeApi, caseId]);
  const [data, setData] = useState<Data | null>(null);
  const [saved, setSaved] = useState<Data>({});
  const [version, setVersion] = useState(0);
  const [step, setStep] = useState(STEPS[0].id);
  const [leavingTo, setLeavingTo] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const action = useAction();
  const c = loaded.data;

  useEffect(() => {
    if (c && data === null) {
      setData({ ...c.app_data });
      setSaved({ ...c.app_data });
      setVersion(c.data_version);
    }
  }, [c, data]);

  const current = STEPS.find((s) => s.id === step) ?? STEPS[0];
  const dirty = !!data && pick(data, current.sections) !== pick(saved, current.sections);
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  if (!c || !data) return <Card title="Life application">{loaded.error ? <ErrorBanner error={loaded.error} /> : <p>Loading…</p>}</Card>;
  const editable = c.status === "draft" || c.status === "nigo";
  const set = (section: string, patch: Data) => setData((d) => ({ ...d, [section]: { ...(d?.[section] ?? {}), ...patch } }));

  const saveStep = (then?: string) =>
    action.run(async () => {
      setFieldErrors({});
      let v = version;
      for (const section of current.sections) {
        if (JSON.stringify(data[section] ?? null) === JSON.stringify(saved[section] ?? null)) continue;
        try {
          const out = await api.saveLifeSection(c.id, section, clean(data[section] ?? {}), v);
          v = out.data_version;
          setSaved((s) => ({ ...s, [section]: data[section] }));
        } catch (e) {
          if (e instanceof ApiError) setFieldErrors((e.details?.fields as Record<string, string>) ?? {});
          setVersion(v);
          throw e;
        }
      }
      setVersion(v);
      setLeavingTo(null);
      if (then) setStep(then);
    });

  const goTo = (target: string) => {
    if (target === step) return;
    if (dirty && editable) setLeavingTo(target);
    else setStep(target);
  };
  const discardAndGo = (target: string) => {
    setData((d) => ({ ...d, ...Object.fromEntries(current.sections.map((s) => [s, saved[s]])) }));
    setLeavingTo(null);
    setStep(target);
  };
  const index = STEPS.findIndex((s) => s.id === step);
  const next = STEPS[index + 1]?.id;
  const done = (s: Step) => s.sections.length > 0 && s.sections.every((x) => saved[x] !== undefined);

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>
            {c.case_number} · {(data.insured?.name as string) || "New life case"}
          </h1>
          <div className="muted small">
            {c.product_name} · {typeLabel(c.product_type)} · {c.carrier_name} · advisor {c.advisor_name}
          </div>
        </div>
        <div className="row gap">
          <StatusBadge status={c.status} />
          <Link className="btn btn-small" to={`${LIFE_HOME}/cases/${c.id}`}>
            Open case
          </Link>
        </div>
      </div>
      {!editable && (
        <div className="banner banner-info" data-testid="life-read-only">
          This case is {c.status.replace(/_/g, " ")}; only draft or NIGO cases can be changed.
        </div>
      )}
      <ErrorBanner error={action.error} />
      <div className="wizard">
        <nav className="wizard-steps" aria-label="Life application steps">
          <ol>
            {STEPS.map((s, i) => (
              <li key={s.id}>
                <button
                  className={`wizard-step ${s.id === step ? "active" : ""}`}
                  disabled={action.busy}
                  aria-current={s.id === step ? "step" : undefined}
                  onClick={() => goTo(s.id)}
                >
                  <span className="wizard-num">{done(s) ? "✓" : i + 1}</span> {s.label}
                </button>
              </li>
            ))}
          </ol>
          <dl className="facts small">
            <div>
              <dt>Version</dt>
              <dd className="mono" data-testid="life-version">
                {version}
              </dd>
            </div>
          </dl>
        </nav>
        <Card title={current.label} testId="life-step">
          {leavingTo && (
            <div className="banner banner-warning row gap wrap" role="alertdialog" aria-label="Unsaved changes"
                 data-testid="life-unsaved-guard">
              <span>You have unsaved changes in {current.label}.</span>
              <button className="btn btn-small btn-primary" disabled={action.busy} onClick={() => void saveStep(leavingTo)}>
                Save and go
              </button>
              <button className="btn btn-small" disabled={action.busy} onClick={() => discardAndGo(leavingTo)}>
                Discard changes
              </button>
              <button className="btn btn-small" disabled={action.busy} onClick={() => setLeavingTo(null)}>
                Stay here
              </button>
            </div>
          )}
          {Object.keys(fieldErrors).length > 0 && (
            <ul className="plain small field-errors" data-testid="life-field-errors">
              {Object.entries(fieldErrors).map(([f, m]) => (
                <li key={f}>
                  <span className="mono">{f}</span>: {m}
                </li>
              ))}
            </ul>
          )}
          <fieldset disabled={!editable} style={{ border: "none", padding: 0, margin: 0 }}>
            <StepForm step={step} data={data} set={set} setData={setData} productType={c.product_type} />
          </fieldset>
          {step !== "review" && editable && (
            <div className="row gap action-bar">
              <button className="btn btn-primary" disabled={action.busy} onClick={() => void saveStep(next)}>
                Save and continue
              </button>
              <button className="btn" disabled={action.busy || !dirty} onClick={() => void saveStep()}>
                Save
              </button>
            </div>
          )}
          {step === "review" && <Review data={saved} caseId={c.id} productType={c.product_type} />}
        </Card>
      </div>
    </div>
  );
}

function F({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label>
      <span>{label}</span>
      {children}
    </label>
  );
}

function Check({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="row gap check-row">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>{label}</span>
    </label>
  );
}

const num = (v: string) => (v === "" ? undefined : Number(v));

function StepForm({ step, data, set, setData, productType }: {
  step: string;
  data: Data;
  set: (section: string, patch: Data) => void;
  setData: (fn: (d: Data | null) => Data) => void;
  productType: string;
}) {
  const ins = data.insured ?? {};
  const own = data.owner ?? { same_as_insured: true };
  const app = data.application ?? {};
  switch (step) {
    case "insured":
      return (
        <div className="stack">
          <div className="form-grid">
            <F label="Insured full name">
              <input value={ins.name ?? ""} onChange={(e) => set("insured", { name: e.target.value })} />
            </F>
            <F label="Date of birth">
              <input type="date" value={ins.dob ?? ""} onChange={(e) => set("insured", { dob: e.target.value })} />
            </F>
            <F label="Stated age">
              <input type="number" min={0} max={120} value={ins.stated_age ?? ""}
                     onChange={(e) => set("insured", { stated_age: num(e.target.value) })} />
            </F>
            <F label="State (e.g. OH)">
              <input maxLength={2} value={ins.state ?? ""} onChange={(e) => set("insured", { state: e.target.value.toUpperCase() })} />
            </F>
            <F label="Email">
              <input type="email" value={ins.email ?? ""} onChange={(e) => set("insured", { email: e.target.value })} />
            </F>
            <F label="Phone">
              <input value={ins.phone ?? ""} onChange={(e) => set("insured", { phone: e.target.value })} />
            </F>
          </div>
          <Check label="The owner is the insured" checked={own.same_as_insured !== false}
                 onChange={(v) => set("owner", { same_as_insured: v, ...(v ? { name: "" } : {}) })} />
          {own.same_as_insured === false && (
            <div className="form-grid">
              <F label="Owner full name">
                <input value={own.name ?? ""} onChange={(e) => set("owner", { name: e.target.value })} />
              </F>
            </div>
          )}
          <p className="small muted">The full Social Security number is not collected on this screen.</p>
        </div>
      );
    case "policy":
      return (
        <div className="form-grid">
          <F label="Application signed on">
            <input type="date" value={app.signed_date ?? ""} onChange={(e) => set("application", { signed_date: e.target.value })} />
          </F>
          <F label="Face amount (USD)">
            <input type="number" min={1} value={app.face_amount ?? ""}
                   onChange={(e) => set("application", { face_amount: num(e.target.value) })} />
          </F>
          {productType === "term_life" && (
            <F label="Term (years)">
              <input type="number" min={1} max={40} value={app.term_years ?? ""}
                     onChange={(e) => set("application", { term_years: num(e.target.value) })} />
            </F>
          )}
          <F label="Premium payment">
            <select value={data.payment?.method ?? ""} onChange={(e) => set("payment", { method: e.target.value || undefined })}>
              <option value="">Choose…</option>
              <option value="eft">Bank draft (EFT)</option>
              <option value="check">Check</option>
            </select>
          </F>
        </div>
      );
    case "beneficiaries":
      return <BeneficiaryList data={data} setData={setData} />;
    case "health": {
      const answers: Data[] = data.health?.questions ?? [];
      const setAnswer = (id: string, text: string, patch: Data) => {
        const others = answers.filter((a) => a.id !== id);
        const mine = { id, text, ...(answers.find((a) => a.id === id) ?? {}), ...patch };
        setData((d) => ({ ...d, health: { questions: [...others, mine].sort((a, b) => a.id.localeCompare(b.id)) } }));
      };
      return (
        <div className="stack">
          {HEALTH_QUESTIONS.map((q) => {
            const a = answers.find((x) => x.id === q.id) ?? {};
            return (
              <fieldset key={q.id} className="health-q" data-testid={`health-${q.id}`}>
                <legend>{q.text}</legend>
                {["No", "Yes"].map((v) => (
                  <label key={v} className="row gap check-row">
                    <input type="radio" name={`h-${q.id}`} checked={a.answer === v}
                           onChange={() => setAnswer(q.id, q.text, { answer: v, ...(v === "No" ? { details: "" } : {}) })} />
                    <span>{v}</span>
                  </label>
                ))}
                {a.answer === "Yes" && (
                  <F label="Details (required for a Yes answer)">
                    <textarea rows={2} value={a.details ?? ""} onChange={(e) => setAnswer(q.id, q.text, { details: e.target.value })} />
                  </F>
                )}
              </fieldset>
            );
          })}
          <p className="small muted">Provisional question set until the product owner confirms the health questions.</p>
        </div>
      );
    }
    case "producer":
      return (
        <div className="stack">
          <div className="form-grid">
            <F label="Producer NPN">
              <input inputMode="numeric" value={data.producer?.npn ?? ""} onChange={(e) => set("producer", { npn: e.target.value })} />
            </F>
          </div>
          <Check label="The producer is appointed with the carrier" checked={!!data.producer?.appointed}
                 onChange={(v) => set("producer", { appointed: v })} />
          <Check label="This policy replaces existing coverage" checked={!!data.replacement?.is_replacement}
                 onChange={(v) => set("replacement", { is_replacement: v })} />
        </div>
      );
    case "signatures": {
      const sig = data.signatures ?? {};
      const forms = data.forms ?? {};
      const current = data.product?.current_illustration_version as string | undefined;
      return (
        <div className="stack">
          <strong className="small">Signatures</strong>
          <Check label="Agent signed" checked={!!sig.agent} onChange={(v) => set("signatures", { agent: v })} />
          <Check label="Insured signed" checked={!!sig.insured} onChange={(v) => set("signatures", { insured: v })} />
          <Check label="Owner signed" checked={!!sig.owner} onChange={(v) => set("signatures", { owner: v })} />
          <strong className="small">Forms</strong>
          <Check label="HIPAA authorization signed" checked={!!forms.hipaa_authorization}
                 onChange={(v) => set("forms", { hipaa_authorization: v })} />
          <Check label="EFT authorization signed" checked={!!forms.eft_authorization}
                 onChange={(v) => set("forms", { eft_authorization: v })} />
          {data.replacement?.is_replacement && (
            <Check label="Replacement notice signed" checked={!!forms.replacement_notice}
                   onChange={(v) => set("forms", { replacement_notice: v })} />
          )}
          {ILLUSTRATED.has(productType) && (
            <div className="form-grid">
              <F label={`Illustration version signed${current ? ` (current: ${current})` : ""}`}>
                <input value={forms.illustration_version ?? ""} onChange={(e) => set("forms", { illustration_version: e.target.value })} />
              </F>
            </div>
          )}
        </div>
      );
    }
    default:
      return null;
  }
}

function BeneficiaryList({ data, setData }: { data: Data; setData: (fn: (d: Data | null) => Data) => void }) {
  const ben = data.beneficiaries ?? { primary: [], contingent: [] };
  const update = (kind: "primary" | "contingent", rows: Data[]) =>
    setData((d) => ({ ...d, beneficiaries: { primary: [], contingent: [], ...(d?.beneficiaries ?? {}), [kind]: rows } }));
  const list = (kind: "primary" | "contingent") => {
    const rows: Data[] = ben[kind] ?? [];
    const total = rows.reduce((s, r) => s + (Number(r.share_pct) || 0), 0);
    return (
      <div className="stack" data-testid={`bene-${kind}`}>
        <strong className="small">
          {kind === "primary" ? "Primary" : "Contingent"} beneficiaries · shares total {total}%
        </strong>
        {rows.map((r, i) => (
          <div key={i} className="form-grid">
            <F label="Name">
              <input value={r.name ?? ""} onChange={(e) => update(kind, rows.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} />
            </F>
            <F label="Relationship">
              <input value={r.relationship ?? ""}
                     onChange={(e) => update(kind, rows.map((x, j) => (j === i ? { ...x, relationship: e.target.value } : x)))} />
            </F>
            <F label="Share %">
              <input type="number" min={0} max={100} value={r.share_pct ?? ""}
                     onChange={(e) => update(kind, rows.map((x, j) => (j === i ? { ...x, share_pct: num(e.target.value) } : x)))} />
            </F>
            <button type="button" className="btn btn-small" onClick={() => update(kind, rows.filter((_, j) => j !== i))}>
              Remove
            </button>
          </div>
        ))}
        <button type="button" className="btn btn-small" onClick={() => update(kind, [...rows, { name: "", share_pct: undefined }])}>
          Add {kind} beneficiary
        </button>
      </div>
    );
  };
  return (
    <div className="stack">
      {list("primary")}
      {list("contingent")}
      <p className="small muted">Primary shares must total 100% (checked by the readiness rule BENE-100).</p>
    </div>
  );
}

function Review({ data, caseId, productType }: { data: Data; caseId: string; productType: string }) {
  const rows: [string, string][] = [
    ["Insured", [data.insured?.name, data.insured?.dob, data.insured?.state].filter(Boolean).join(" · ") || "—"],
    ["Owner", data.owner?.same_as_insured === false ? data.owner?.name || "—" : "Same as insured"],
    ["Face amount", data.application?.face_amount ? `$${Number(data.application.face_amount).toLocaleString()}` : "—"],
    ...(productType === "term_life" ? [["Term", data.application?.term_years ? `${data.application.term_years} years` : "—"] as [string, string]] : []),
    ["Primary beneficiaries", (data.beneficiaries?.primary ?? []).map((b: Data) => `${b.name} ${b.share_pct}%`).join(", ") || "—"],
    ["Health answers", (data.health?.questions ?? []).map((q: Data) => `${q.id} ${q.answer ?? "?"}`).join(", ") || "—"],
    ["Producer appointed", data.producer?.appointed ? "Yes" : "No"],
    ["Signatures", ["agent", "insured", "owner"].filter((k) => data.signatures?.[k]).join(", ") || "none"],
  ];
  return (
    <div className="stack" data-testid="life-review">
      <dl className="facts">
        {rows.map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
      <p className="small muted">
        Saved. Whether the application is complete is decided by the NIGO readiness check on the case.
      </p>
      <div className="row gap">
        <Link className="btn btn-primary" to={`${LIFE_HOME}/cases/${caseId}`} data-testid="life-open-case">
          Open case and run the readiness check
        </Link>
      </div>
    </div>
  );
}
