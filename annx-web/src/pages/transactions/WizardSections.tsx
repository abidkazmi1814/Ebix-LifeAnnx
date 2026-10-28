/* eslint-disable @typescript-eslint/no-explicit-any */
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { Badge, Empty, useLoad } from "@lifeannx/components/ui";
import type { Finding, TxDetail } from "../../api/types";
import { useApi } from "../../auth";
import { label } from "../shelf/common";

// Code lists (mirror backend annx/transactions/sections.py and annx/shelf/restrictions.py; PD-21)
const PLAN_TYPES = ["non_qualified", "traditional_ira", "roth_ira", "sep_ira", "inherited_ira"];
const OWNER_TYPES = ["individual", "joint", "trust", "entity"];
const PAYMENT_METHODS = ["check", "wire", "exchange_1035", "direct_transfer", "rollover"];
const PROGRAMS = ["dollar_cost_averaging", "systematic_withdrawal", "auto_rebalancing"];
const PAYOUT_OPTIONS = ["none_deferred", "life_only", "life_with_period_certain", "period_certain", "joint_life"];
const RELATIONSHIPS = ["spouse", "child", "parent", "sibling", "trust", "estate", "other"];

interface Props {
  tx: TxDetail;
  section: string;
  readOnly: boolean;
  busy: boolean;
  onSave: (value: unknown, next: boolean) => void;
  /** The edited section while it differs from what is saved, or null when there is nothing unsaved. */
  onDraftChange?: (unsaved: unknown | null) => void;
  /** Required entries and messages for missing or invalid ones (from the server, user decision 2026-10-28). */
  status?: FieldStatus;
  /** Everything this section still needs, listed above the form. */
  needs?: Finding[];
}

export interface FieldStatus {
  required: Set<string>;
  messages: Record<string, string[]>; // field path -> messages
}
const NO_STATUS: FieldStatus = { required: new Set(), messages: {} };
const Status = createContext<FieldStatus>(NO_STATUS);

/** One wizard section: a draft edited locally and saved as a whole. */
export function SectionForm(props: Props) {
  const [draft, setDraft] = useState<any>(props.tx.data[props.section] ?? {});
  const [saved] = useState(() => JSON.stringify(clean(props.tx.data[props.section] ?? {})));
  const set = (patch: any) => setDraft((d: any) => ({ ...d, ...patch }));
  useEffect(() => {
    const now = clean(draft);
    props.onDraftChange?.(JSON.stringify(now) === saved ? null : now);
  }, [draft]); // the form is re-created after every save (its key carries the version), which resets `saved`
  const body = renderSection(props, draft, set);
  return (
    <Status.Provider value={props.status ?? NO_STATUS}>
    <form
      onSubmit={(e) => {
        e.preventDefault();
        props.onSave(clean(draft), true);
      }}
    >
      {!props.readOnly && !!props.needs?.length && (
        <div className="banner banner-warning" role="status" data-testid="section-needs">
          <strong>Still needed in this step before you can validate:</strong>
          <ul className="plain">
            {props.needs.map((f, i) => (
              <li key={i}>{f.message}</li>
            ))}
          </ul>
        </div>
      )}
      <fieldset disabled={props.readOnly} style={{ border: "none", padding: 0, margin: 0 }}>
        {body}
        {!props.readOnly && (
          <div className="row gap action-bar">
            <button className="btn btn-primary" disabled={props.busy}>
              Save and continue
            </button>
            <button type="button" className="btn" disabled={props.busy} onClick={() => props.onSave(clean(draft), false)}>
              Save
            </button>
          </div>
        )}
      </fieldset>
      <p className="small muted">
        Fields marked <span className="req">*</span> are required before you can validate. Saving keeps your progress.
      </p>
    </form>
    </Status.Provider>
  );
}

/** Drop empty strings so a cleared field is saved as "not entered". */
export function clean(value: any): any {
  if (Array.isArray(value)) return value.map(clean);
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value)) if (v !== "" && v !== undefined) out[k] = clean(v);
    return out;
  }
  return value;
}

/** A labelled entry; with `path`, it shows the required mark and any message for that entry. */
function Field({ label: text, path, children }: { label: string; path?: string; children: ReactNode }) {
  const { required, messages } = useContext(Status);
  const msgs = path ? messages[path] : undefined;
  return (
    <label className={msgs ? "field-invalid" : undefined}>
      <span>
        {text}
        {path && required.has(path) && <Req />}
      </span>
      {children}
      {msgs && (
        <span className="field-msg" role="alert">
          {msgs.join("; ")}
        </span>
      )}
    </label>
  );
}

function Req() {
  return (
    <span className="req" title="Required">
      *<span className="sr-only"> (required)</span>
    </span>
  );
}

/** Messages for an entry without its own input (a list, a total). */
function Note({ path }: { path: string }) {
  const { messages } = useContext(Status);
  const msgs = messages[path];
  return msgs ? (
    <div className="field-msg" role="alert">
      {msgs.join("; ")}
    </div>
  ) : null;
}

function Heading({ text, path }: { text: string; path: string }) {
  const { required } = useContext(Status);
  return (
    <h4>
      {text}
      {required.has(path) && <Req />}
    </h4>
  );
}

function Tick({ path, text, checked, onChange }: {
  path: string;
  text: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  const { required, messages } = useContext(Status);
  return (
    <div className={messages[path] ? "field-invalid" : undefined}>
      <label className="small" style={{ display: "block" }}>
        <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} /> {text}
        {required.has(path) && <Req />}
      </label>
      <Note path={path} />
    </div>
  );
}

function Choice({ value, options, onChange, ariaLabel }: { value: any; options: string[]; onChange: (v: any) => void; ariaLabel?: string }) {
  return (
    <select aria-label={ariaLabel} value={value ?? ""} onChange={(e) => onChange(e.target.value || undefined)}>
      <option value="">Choose…</option>
      {options.map((o) => (
        <option key={o} value={o}>
          {label(o)}
        </option>
      ))}
    </select>
  );
}

const num = (v: string) => (v === "" ? undefined : Number(v));

function PersonFields({ person: saved, onChange, prefix, path }: {
  person?: any;
  onChange: (p: any) => void;
  prefix: string;
  path: string;
}) {
  const person = saved ?? {}; // a saved application holds null for a person not entered yet
  const set = (patch: any) => onChange({ ...person, ...patch });
  return (
    <div className="form-grid">
      <Field label={`${prefix} first name`} path={`${path}.first_name`}>
        <input value={person.first_name ?? ""} maxLength={80} onChange={(e) => set({ first_name: e.target.value })} />
      </Field>
      <Field label={`${prefix} last name`} path={`${path}.last_name`}>
        <input value={person.last_name ?? ""} maxLength={80} onChange={(e) => set({ last_name: e.target.value })} />
      </Field>
      <Field label="Date of birth" path={`${path}.dob`}>
        <input type="date" value={person.dob ?? ""} onChange={(e) => set({ dob: e.target.value })} />
      </Field>
      <Field label="Tax ID (last 4 digits only)" path={`${path}.tax_id_last4`}>
        <input
          inputMode="numeric"
          pattern="\d{4}"
          maxLength={4}
          value={person.tax_id_last4 ?? ""}
          onChange={(e) => set({ tax_id_last4: e.target.value })}
        />
      </Field>
      <Field label="Residence state" path={`${path}.state`}>
        <input maxLength={2} value={person.state ?? ""} onChange={(e) => set({ state: e.target.value.toUpperCase() })} />
      </Field>
      <Field label="Email" path={`${path}.email`}>
        <input type="email" value={person.email ?? ""} onChange={(e) => set({ email: e.target.value })} />
      </Field>
    </div>
  );
}

function renderSection({ tx, section }: Props, d: any, set: (patch: any) => void): ReactNode {
  switch (section) {
    case "plan":
      return (
        <div className="form-grid">
          <Field label="Plan type" path="plan.plan_type">
            <Choice value={d.plan_type} options={PLAN_TYPES} onChange={(v) => set({ plan_type: v })} />
          </Field>
          <Field label="Owner type" path="plan.owner_type">
            <Choice value={d.owner_type} options={OWNER_TYPES} onChange={(v) => set({ owner_type: v })} />
          </Field>
        </div>
      );
    case "features": {
      const riders: string[] = d.riders ?? [];
      if (!tx.product.riders.length) return <Empty>{tx.carrier_product_code} offers no riders.</Empty>;
      return (
        <div className="badges">
          {tx.product.riders.map((r) => (
            <label key={r} className="assignment">
              <input
                type="checkbox"
                checked={riders.includes(r)}
                onChange={(e) => set({ riders: e.target.checked ? [...riders, r] : riders.filter((x) => x !== r) })}
              />{" "}
              {r}
            </label>
          ))}
        </div>
      );
    }
    case "parties": {
      const bens: any[] = d.beneficiaries ?? [];
      const sameAsOwner = d.annuitant_same_as_owner ?? true;
      return (
        <>
          <h4>Owner</h4>
          <PersonFields prefix="Owner" path="parties.owner" person={d.owner} onChange={(owner) => set({ owner })} />
          {tx.data.plan?.owner_type === "joint" && (
            <>
              <h4>Joint owner</h4>
              <PersonFields prefix="Joint owner" path="parties.joint_owner" person={d.joint_owner}
                            onChange={(joint_owner) => set({ joint_owner })} />
            </>
          )}
          <label className="small">
            <input
              type="checkbox"
              checked={sameAsOwner}
              onChange={(e) => set({ annuitant_same_as_owner: e.target.checked, annuitant: e.target.checked ? undefined : {} })}
            />{" "}
            Annuitant is the owner
          </label>
          {!sameAsOwner && (
            <>
              <h4>Annuitant</h4>
              <PersonFields prefix="Annuitant" path="parties.annuitant" person={d.annuitant}
                            onChange={(annuitant) => set({ annuitant })} />
            </>
          )}
          <Heading text="Beneficiaries" path="parties.beneficiaries" />
          <Note path="parties.beneficiaries" />
          {bens.map((b, i) => {
            const setB = (patch: any) => set({ beneficiaries: bens.map((x, j) => (i === j ? { ...x, ...patch } : x)) });
            return (
              <div key={i} className="form-grid" data-testid="beneficiary">
                <Field label="Name" path={`parties.beneficiaries.${i}.name`}>
                  <input value={b.name ?? ""} onChange={(e) => setB({ name: e.target.value })} />
                </Field>
                <Field label="Relationship" path={`parties.beneficiaries.${i}.relationship`}>
                  <Choice value={b.relationship} options={RELATIONSHIPS} onChange={(v) => setB({ relationship: v })} />
                </Field>
                <Field label="Primary or contingent">
                  <select value={b.kind ?? "primary"} onChange={(e) => setB({ kind: e.target.value })}>
                    <option value="primary">primary</option>
                    <option value="contingent">contingent</option>
                  </select>
                </Field>
                <Field label="Percent" path={`parties.beneficiaries.${i}.percent`}>
                  <input type="number" min={0} max={100} value={b.percent ?? ""} onChange={(e) => setB({ percent: num(e.target.value) })} />
                </Field>
                <button type="button" className="btn btn-small" onClick={() => set({ beneficiaries: bens.filter((_, j) => j !== i) })}>
                  Remove
                </button>
                <Note path={`parties.beneficiaries.${i}`} />
              </div>
            );
          })}
          <button type="button" className="btn btn-small" onClick={() => set({ beneficiaries: [...bens, { kind: "primary" }] })}>
            Add beneficiary
          </button>
        </>
      );
    }
    case "payments": {
      const ex: any[] = d.exchanges ?? [];
      return (
        <>
          <div className="form-grid">
            <Field path="payments.premium" label={`Premium${tx.product.premium ? ` ($${tx.product.premium.min.toLocaleString()}–$${tx.product.premium.max.toLocaleString()})` : ""}`}>
              <input type="number" min={0} step="0.01" value={d.premium ?? ""} onChange={(e) => set({ premium: num(e.target.value) })} />
            </Field>
            <Field label="Payment method" path="payments.method">
              <Choice value={d.method} options={PAYMENT_METHODS} onChange={(v) => set({ method: v })} />
            </Field>
            <Field label="Replaces an existing policy?" path="payments.is_replacement">
              <select
                value={d.is_replacement === undefined ? "" : String(d.is_replacement)}
                onChange={(e) => set({ is_replacement: e.target.value === "" ? undefined : e.target.value === "true" })}
              >
                <option value="">Choose…</option>
                <option value="false">No</option>
                <option value="true">Yes</option>
              </select>
            </Field>
          </div>
          <Heading text="1035 exchanges and replaced policies" path="payments.exchanges" />
          <Note path="payments.exchanges" />
          {ex.map((x, i) => {
            const setX = (patch: any) => set({ exchanges: ex.map((y, j) => (i === j ? { ...y, ...patch } : y)) });
            return (
              <div key={i} className="form-grid">
                <Field label="Company">
                  <input value={x.company ?? ""} onChange={(e) => setX({ company: e.target.value })} />
                </Field>
                <Field label="Policy number">
                  <input value={x.policy_number ?? ""} onChange={(e) => setX({ policy_number: e.target.value })} />
                </Field>
                <Field label="Amount">
                  <input type="number" min={0} value={x.amount ?? ""} onChange={(e) => setX({ amount: num(e.target.value) })} />
                </Field>
                <button type="button" className="btn btn-small" onClick={() => set({ exchanges: ex.filter((_, j) => j !== i) })}>
                  Remove
                </button>
              </div>
            );
          })}
          <button type="button" className="btn btn-small" onClick={() => set({ exchanges: [...ex, {}] })}>
            Add policy
          </button>
        </>
      );
    }
    case "allocations": {
      const alloc: any[] = d.allocations ?? [];
      const programs: string[] = d.programs ?? [];
      const pct = (code: string) => alloc.find((a) => a.code === code)?.percent ?? "";
      const setPct = (code: string, v: string) => {
        const rest = alloc.filter((a) => a.code !== code);
        set({ allocations: v === "" ? rest : [...rest, { code, percent: Number(v) }] });
      };
      const total = alloc.reduce((s, a) => s + (a.percent ?? 0), 0);
      return (
        <>
          <table className="table compact">
            <tbody>
              {tx.product.allocations.map((a) => (
                <tr key={a.code}>
                  <td>
                    <span className="mono small">{a.code}</span> {a.name}
                  </td>
                  <td style={{ width: 110 }}>
                    <input
                      type="number"
                      min={0}
                      max={100}
                      aria-label={`${a.code} percent`}
                      value={pct(a.code)}
                      onChange={(e) => setPct(a.code, e.target.value)}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className={`small ${total === 100 ? "muted" : "warn-text"}`} data-testid="allocation-total">
            Total {total}%
          </div>
          <Note path="allocations.allocations" />
          <h4>Programs</h4>
          <div className="badges">
            {PROGRAMS.map((p) => (
              <label key={p} className="assignment">
                <input
                  type="checkbox"
                  checked={programs.includes(p)}
                  onChange={(e) => set({ programs: e.target.checked ? [...programs, p] : programs.filter((x) => x !== p) })}
                />{" "}
                {label(p)}
              </label>
            ))}
          </div>
        </>
      );
    }
    case "payout":
      return (
        <div className="form-grid">
          <Field label="Annuity date" path="payout.annuity_date">
            <input type="date" value={d.annuity_date ?? ""} onChange={(e) => set({ annuity_date: e.target.value })} />
          </Field>
          <Field label="Payout option" path="payout.payout_option">
            <Choice value={d.payout_option} options={PAYOUT_OPTIONS} onChange={(v) => set({ payout_option: v })} />
          </Field>
        </div>
      );
    case "authorizations":
      return (
        <>
          {(
            [
              ["e_signature", "The client will sign electronically"],
              ["disclosure_acknowledged", "The client received and acknowledged the disclosure"],
              ["replacement_notice_signed", "Replacement notice signed (if replacing a policy)"],
            ] as const
          ).map(([k, text]) => (
            <Tick key={k} path={`authorizations.${k}`} text={text} checked={!!d[k]} onChange={(v) => set({ [k]: v })} />
          ))}
          <div className="form-grid">
            <Field label="Application signed on" path="authorizations.signed_date">
              <input type="date" value={d.signed_date ?? ""} onChange={(e) => set({ signed_date: e.target.value })} />
            </Field>
          </div>
        </>
      );
    case "questions":
      return <QuestionsSection tx={tx} answers={d.answers ?? {}} onChange={(answers) => set({ answers })} />;
    case "producers": {
      const prods: any[] = d.producers ?? [];
      const total = prods.reduce((s, p) => s + (p.split_percent ?? 0), 0);
      return (
        <>
          {prods.map((p, i) => {
            const setP = (patch: any) => set({ producers: prods.map((x, j) => (i === j ? { ...x, ...patch } : x)) });
            return (
              <div key={i} className="form-grid" data-testid="producer">
                <Field label="Producer" path={`producers.producers.${i}.name`}>
                  <input required value={p.name ?? ""} onChange={(e) => setP({ name: e.target.value })} />
                </Field>
                <Field label="Rep code" path={`producers.producers.${i}.rep_code`}>
                  <input value={p.rep_code ?? ""} maxLength={20} onChange={(e) => setP({ rep_code: e.target.value })} />
                </Field>
                <Field label="Split %" path={`producers.producers.${i}.split_percent`}>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    required
                    value={p.split_percent ?? ""}
                    onChange={(e) => setP({ split_percent: num(e.target.value) })}
                  />
                </Field>
                <button type="button" className="btn btn-small" onClick={() => set({ producers: prods.filter((_, j) => j !== i) })}>
                  Remove
                </button>
              </div>
            );
          })}
          <div className={`small ${total === 100 ? "muted" : "warn-text"}`}>Total split {total}%</div>
          <Note path="producers.producers" />
          <button type="button" className="btn btn-small" onClick={() => set({ producers: [...prods, { name: "", split_percent: 0 }] })}>
            Add producer
          </button>
        </>
      );
    }
    default:
      return <Empty>Unknown section.</Empty>;
  }
}

/** Client questions (LA-TXN-03): the server says which are shown and required for this transaction's saved data. */
function QuestionsSection({ tx, answers, onChange }: { tx: TxDetail; answers: Record<string, any>; onChange: (a: any) => void }) {
  const api = useApi();
  const qs = useLoad(() => api.transactionQuestions(tx.id), [api, tx.id, tx.data_version]);
  if (!qs.data) return <p>Loading…</p>;
  const shown = qs.data.questions.filter((q) => q.shown);
  const hidden = qs.data.questions.length - shown.length;
  return (
    <>
      {shown.length === 0 && <Empty>Your firm has no questions for this application.</Empty>}
      {shown.map((q) => (
        <fieldset key={q.code} className="action-group" data-testid="client-question">
          <legend>
            {q.text} {q.required && <Badge tone="info">required</Badge>}
          </legend>
          <Note path={`questions.answers.${q.code}`} />
          <div className="badges">
            {q.options.map((o) => {
              const current = answers[q.code];
              const checked = Array.isArray(current) ? current.includes(o.code) : current === o.code;
              return (
                <label key={o.code} className="assignment">
                  <input
                    type={q.kind === "multi_choice" ? "checkbox" : "radio"}
                    name={q.code}
                    checked={checked}
                    onChange={(e) => {
                      if (q.kind !== "multi_choice") return onChange({ ...answers, [q.code]: o.code });
                      const list: string[] = Array.isArray(current) ? current : [];
                      onChange({ ...answers, [q.code]: e.target.checked ? [...list, o.code] : list.filter((c) => c !== o.code) });
                    }}
                  />{" "}
                  {o.label}
                </label>
              );
            })}
          </div>
        </fieldset>
      ))}
      {hidden > 0 && (
        <p className="small muted">
          {hidden} more question(s) depend on the client's details or earlier answers; save to see whether they apply.
        </p>
      )}
    </>
  );
}
