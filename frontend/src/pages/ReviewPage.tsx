import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import type { AIJob, Alternative, BIReview, CheckResult } from "../api/types";
import { useApi, useAuth } from "../auth";
import { AIOutputCard } from "../components/AIOutputCard";
import { Badge, Card, Empty, ErrorBanner, StatusBadge, formatDate, useAction, useLoad } from "../components/ui";

const PROFILE_FIELDS: { key: string; label: string; type: "number" | "select"; options?: string[] }[] = [
  { key: "age", label: "Age", type: "number" },
  { key: "annual_income", label: "Annual income", type: "number" },
  { key: "net_worth", label: "Net worth", type: "number" },
  { key: "liquid_net_worth", label: "Liquid net worth", type: "number" },
  { key: "liquidity_needs", label: "Liquidity needs", type: "number" },
  { key: "time_horizon_years", label: "Time horizon (years)", type: "number" },
  { key: "investment_objective", label: "Objective", type: "select",
    options: ["growth", "income", "preservation", "accumulation", "legacy"] },
  { key: "risk_tolerance", label: "Risk tolerance", type: "select", options: ["conservative", "moderate", "aggressive"] },
  { key: "tax_status", label: "Tax status", type: "select", options: ["qualified", "non_qualified"] },
  { key: "financial_experience", label: "Experience", type: "select",
    options: ["none", "limited", "moderate", "extensive"] },
];
const DISCLOSURES: [string, string][] = [
  ["buyers_guide", "Buyer's guide delivered"],
  ["product_disclosure", "Product disclosure delivered"],
  ["surrender_charges", "Surrender charges explained"],
  ["producer_relationship_and_compensation", "Producer relationship & compensation disclosed"],
];

function words(text: string): number {
  return (text.match(/[A-Za-z0-9][A-Za-z0-9'’-]*/g) ?? []).length;
}

export function ReviewPage() {
  const { reviewId = "" } = useParams();
  const api = useApi();
  const { can } = useAuth();
  const rv = useLoad(() => api.getReview(reviewId), [api, reviewId]);
  const kase = useLoad(
    () => (rv.data ? api.getCase(rv.data.case_id) : Promise.resolve(undefined)),
    [api, rv.data?.case_id],
  );
  const jobs = useLoad(
    () => (rv.data ? api.caseJobs(rv.data.case_id) : Promise.resolve([] as AIJob[])),
    [api, rv.data?.case_id],
  );
  const [draft, setDraft] = useState<BIReview | null>(null);
  const [reason, setReason] = useState("");
  const [override, setOverride] = useState("");
  const action = useAction();

  useEffect(() => {
    if (rv.data) setDraft(structuredClone(rv.data));
  }, [rv.data]);

  if (rv.error) return <ErrorBanner error={rv.error} />;
  const review = rv.data;
  if (!review || !draft) return <p className="muted">Loading…</p>;

  const editable = can("review:edit") && ["draft", "returned"].includes(review.status);
  const deciding = can("review:decide") && review.status === "submitted";
  const checks = review.check_results?.results ?? [];
  const openBlockers = review.check_results?.open_blockers ?? [];
  const aiJobs = (jobs.data ?? []).filter((j) => j.task === "bi_quality_review" && j.subject_id === review.id);

  const setSection = (section: keyof BIReview, key: string, value: unknown) =>
    setDraft((d) => (d ? { ...d, [section]: { ...(d[section] as object), [key]: value } } : d));

  const save = () =>
    action.run(async () => {
      const updated = await api.updateReview(review.id, {
        consumer_profile: draft.consumer_profile,
        recommendation: draft.recommendation,
        rationale: draft.rationale,
        alternatives: draft.alternatives.filter((a) => a.description.trim()),
        disclosures: draft.disclosures,
        replacement: draft.replacement,
      });
      await api.checkReview(updated.id);
      await rv.reload();
    });
  const check = () =>
    action.run(async () => {
      await api.checkReview(review.id);
      await rv.reload();
    });
  const submit = () =>
    action.run(async () => {
      await api.submitReview(review.id);
      await rv.reload();
    });
  const decide = (kind: "approve" | "return" | "close") =>
    action.run(async () => {
      await api.decideReview(review.id, kind, reason, override);
      setReason("");
      setOverride("");
      await rv.reload();
    });
  const aiReview = () =>
    action.run(async () => {
      await api.runAI("bi_quality_review", review.case_id, review.id);
      await jobs.reload();
    });
  const evidence = () =>
    action.run(async () => {
      const html = await api.evidencePackHtml(review.id);
      const url = URL.createObjectURL(new Blob([html], { type: "text/html" }));
      window.open(url, "_blank", "noopener");
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    });
  const dispose = async (job: AIJob, why?: string) => {
    if (why === undefined) await api.acceptJob(job.id);
    else await api.dismissJob(job.id, why);
    await jobs.reload();
  };

  const num = (v: unknown) => (v === null || v === undefined || v === "" ? "" : String(v));
  const toNum = (v: string) => (v === "" ? null : Number(v));

  return (
    <div className="stack" data-testid="review-page">
      <div className="page-head">
        <div>
          <h1>Best-interest review</h1>
          <div className="muted">
            {kase.data && (
              <Link to={`/cases/${kase.data.id}`} className="mono">
                {kase.data.case_number}
              </Link>
            )}{" "}
            · {kase.data?.product_name} · advisor {kase.data?.advisor_name}
          </div>
        </div>
        <div className="row gap">
          <StatusBadge status={review.status} />
          <button className="btn" onClick={evidence} disabled={action.busy}>
            Evidence pack
          </button>
        </div>
      </div>
      <div className="banner banner-info small">
        LifeAnnx checks that the recommendation is documented. It does not decide suitability; the reviewer does.
      </div>
      <ErrorBanner error={action.error} />
      {review.override_reason && (
        <div className="banner banner-warning">Approved with override: {review.override_reason}</div>
      )}
      {review.decision_reason && (
        <div className="banner banner-info">
          Reviewer note ({formatDate(review.decided_at, true)}): {review.decision_reason}
        </div>
      )}

      <div className="grid-2">
        <div className="stack">
          <Card title="Consumer profile">
            <div className="form-grid">
              {PROFILE_FIELDS.map((f) => (
                <label key={f.key}>
                  <span>{f.label}</span>
                  {f.type === "select" ? (
                    <select
                      disabled={!editable}
                      value={num(draft.consumer_profile[f.key])}
                      onChange={(e) => setSection("consumer_profile", f.key, e.target.value || null)}
                    >
                      <option value="">—</option>
                      {f.options?.map((o) => (
                        <option key={o} value={o}>
                          {o.replace("_", " ")}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type="number"
                      disabled={!editable}
                      value={num(draft.consumer_profile[f.key])}
                      onChange={(e) => setSection("consumer_profile", f.key, toNum(e.target.value))}
                    />
                  )}
                </label>
              ))}
            </div>
          </Card>

          <Card title="Recommendation">
            <div className="form-grid">
              <label>
                <span>Product</span>
                <input disabled value={String(draft.recommendation.product_name ?? "")} />
              </label>
              <label>
                <span>Premium</span>
                <input
                  type="number"
                  disabled={!editable}
                  value={num(draft.recommendation.premium)}
                  onChange={(e) => setSection("recommendation", "premium", toNum(e.target.value))}
                />
              </label>
              <label>
                <span>Surrender period (years)</span>
                <input
                  type="number"
                  disabled={!editable}
                  value={num(draft.recommendation.surrender_period_years)}
                  onChange={(e) => setSection("recommendation", "surrender_period_years", toNum(e.target.value))}
                />
              </label>
            </div>
            <label htmlFor="rationale">
              Rationale <span className="small muted">({words(draft.rationale)} words; minimum 40)</span>
            </label>
            <textarea
              id="rationale"
              rows={5}
              disabled={!editable}
              value={draft.rationale}
              onChange={(e) => setDraft({ ...draft, rationale: e.target.value })}
            />
          </Card>

          <Card title="Alternatives considered">
            {draft.alternatives.length === 0 && <Empty>None recorded.</Empty>}
            {draft.alternatives.map((a, i) => (
              <div className="form-grid" key={i}>
                {(["description", "reason_not_selected"] as (keyof Alternative)[]).map((k) => (
                  <label key={k}>
                    <span>{k === "description" ? "Alternative" : "Why not selected"}</span>
                    <input
                      disabled={!editable}
                      value={a[k]}
                      onChange={(e) => {
                        const next = [...draft.alternatives];
                        next[i] = { ...a, [k]: e.target.value };
                        setDraft({ ...draft, alternatives: next });
                      }}
                    />
                  </label>
                ))}
              </div>
            ))}
            {editable && (
              <button
                className="btn btn-small"
                onClick={() =>
                  setDraft({ ...draft, alternatives: [...draft.alternatives, { description: "", reason_not_selected: "" }] })
                }
              >
                Add alternative
              </button>
            )}
          </Card>

          <Card title="Disclosures and replacement">
            {DISCLOSURES.map(([key, label]) => (
              <label key={key} className="check">
                <input
                  type="checkbox"
                  disabled={!editable}
                  checked={!!draft.disclosures[key]}
                  onChange={(e) => setSection("disclosures", key, e.target.checked)}
                />
                {label}
              </label>
            ))}
            {!!draft.replacement.is_replacement && (
              <div className="form-grid">
                <label className="check">
                  <input
                    type="checkbox"
                    disabled={!editable}
                    checked={!!draft.replacement.comparison_completed}
                    onChange={(e) => setSection("replacement", "comparison_completed", e.target.checked)}
                  />
                  Replacement comparison completed ({String(draft.replacement.type ?? "exchange")})
                </label>
                <label>
                  <span>Existing surrender charge (%)</span>
                  <input
                    type="number"
                    disabled={!editable}
                    value={num(draft.replacement.existing_surrender_charge)}
                    onChange={(e) => setSection("replacement", "existing_surrender_charge", toNum(e.target.value))}
                  />
                </label>
                <label>
                  <span>Benefits lost</span>
                  <input
                    disabled={!editable}
                    value={String(draft.replacement.benefits_lost ?? "")}
                    onChange={(e) => setSection("replacement", "benefits_lost", e.target.value)}
                  />
                </label>
              </div>
            )}
          </Card>
          {editable && (
            <div className="row gap">
              <button className="btn btn-primary" onClick={save} disabled={action.busy}>
                Save and check
              </button>
              <button className="btn" onClick={submit} disabled={action.busy}>
                Submit to reviewer
              </button>
            </div>
          )}
        </div>

        <div className="stack">
          <Card
            title="Completeness checks"
            actions={
              <button className="btn btn-small" onClick={check} disabled={action.busy}>
                Re-run
              </button>
            }
          >
            {checks.length === 0 ? <Empty>Not checked yet.</Empty> : <ChecksList checks={checks} />}
            {review.check_results?.checks_version && (
              <p className="small muted">{review.check_results.checks_version}</p>
            )}
          </Card>

          <Card
            title="AI documentation review"
            actions={
              can("ai:request") && (
                <button className="btn btn-ai" onClick={aiReview} disabled={action.busy} data-testid="ai-bi-review">
                  Run AI quality review
                </button>
              )
            }
          >
            {aiJobs.length === 0 && <Empty>No AI review yet.</Empty>}
            {aiJobs.map((j) => (
              <AIOutputCard
                key={j.id}
                job={j}
                canDispose={can("ai:dispose")}
                onAccept={(job) => dispose(job)}
                onDismiss={(job, why) => dispose(job, why)}
              />
            ))}
          </Card>

          {deciding && (
            <Card title="Reviewer decision" testId="decision-card">
              {openBlockers.length > 0 && (
                <div className="banner banner-warning small">
                  {openBlockers.length} open blocker(s): {openBlockers.join(", ")}. Approving requires an override reason.
                </div>
              )}
              <label htmlFor="decision-reason">Reason (required to return or close)</label>
              <textarea id="decision-reason" rows={2} value={reason} onChange={(e) => setReason(e.target.value)} />
              {openBlockers.length > 0 && (
                <>
                  <label htmlFor="decision-override">Override reason (required to approve)</label>
                  <textarea
                    id="decision-override"
                    rows={2}
                    value={override}
                    onChange={(e) => setOverride(e.target.value)}
                  />
                </>
              )}
              <div className="row gap">
                <button className="btn btn-primary" onClick={() => decide("approve")} disabled={action.busy}>
                  Approve
                </button>
                <button className="btn" onClick={() => decide("return")} disabled={action.busy}>
                  Return to advisor
                </button>
                <button className="btn btn-danger" onClick={() => decide("close")} disabled={action.busy}>
                  Close
                </button>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

function ChecksList({ checks }: { checks: CheckResult[] }) {
  return (
    <ul className="checks">
      {checks.map((c) => (
        <li key={c.code}>
          <Badge tone={c.passed ? "success" : c.severity === "blocker" ? "danger" : "warning"}>
            {c.passed ? "pass" : c.severity}
          </Badge>{" "}
          <span className="strong">{c.title}</span> <span className="mono small muted">{c.code}</span>
          <div className="small">{c.message}</div>
        </li>
      ))}
    </ul>
  );
}
