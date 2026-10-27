import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import type { AIJob, AITask } from "../api/types";
import { useApi, useAuth } from "../auth";
import { AIOutputCard } from "../components/AIOutputCard";
import { FindingsList, ScoreDial } from "../components/FindingsList";
import { Timeline } from "../components/Timeline";
import {
  Badge,
  Card,
  Empty,
  ErrorBanner,
  StatusBadge,
  formatDate,
  useAction,
  useLoad,
} from "../components/ui";

export function CaseDetailPage() {
  const { caseId = "" } = useParams();
  const api = useApi();
  const { can, me } = useAuth();
  const navigate = useNavigate();
  const kase = useLoad(() => api.getCase(caseId), [api, caseId]);
  const run = useLoad(() => api.latestReadiness(caseId), [api, caseId]);
  const jobs = useLoad(() => api.caseJobs(caseId), [api, caseId]);
  const reqs = useLoad(() => api.requirements(caseId), [api, caseId]);
  const tasks = useLoad(() => api.tasks(caseId), [api, caseId]);
  const timeline = useLoad(() => api.timeline(caseId), [api, caseId]);
  const review = useLoad(
    () => (kase.data?.product_line === "annuity" ? api.caseReview(caseId) : Promise.resolve(null)),
    [api, caseId, kase.data?.product_line],
  );
  const action = useAction();
  const [override, setOverride] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const refreshAll = async () => {
    await Promise.all([kase.reload(), run.reload(), jobs.reload(), tasks.reload(), timeline.reload(), reqs.reload()]);
  };

  if (kase.error) return <ErrorBanner error={kase.error} />;
  const c = kase.data;
  if (!c) return <p className="muted">Loading…</p>;
  const r = run.data;
  const nigoJobs = (jobs.data ?? []).filter((j) => j.task !== "bi_quality_review" && j.subject_id === r?.id);
  const submittable = ["draft", "nigo"].includes(c.status);

  const runCheck = () =>
    action.run(async () => {
      run.setData(await api.runReadiness(caseId));
      setNotice(null);
      await Promise.all([timeline.reload(), kase.reload()]);
    });
  const runAI = (task: AITask) =>
    action.run(async () => {
      await api.runAI(task, caseId, r?.id);
      await Promise.all([jobs.reload(), timeline.reload()]);
    });
  const createTasks = () =>
    action.run(async () => {
      const res = await api.tasksFromFindings(caseId, r?.id);
      setNotice(`${res.created.length} task(s) created, ${res.skipped_existing.length} already open.`);
      await Promise.all([tasks.reload(), timeline.reload()]);
    });
  const submit = () =>
    action.run(async () => {
      const res = await api.submitCase(caseId, override);
      setNotice(res.overridden ? "Submitted with a recorded override." : "Submitted.");
      setOverride("");
      await refreshAll();
    });
  const dispose = async (job: AIJob, reason?: string) => {
    if (reason === undefined) await api.acceptJob(job.id);
    else await api.dismissJob(job.id, reason);
    await Promise.all([jobs.reload(), timeline.reload()]);
  };
  const startReview = () =>
    action.run(async () => {
      const rv = await api.startReview(caseId);
      navigate(`/reviews/${rv.id}`);
    });

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1 className="mono">{c.case_number}</h1>
          <div className="muted">
            {c.client_name || "—"} · {c.product_name || c.product_type} · {c.carrier_name}
          </div>
        </div>
        <div className="row gap">
          <StatusBadge status={c.status} />
          {c.carrier_status && <Badge tone="neutral">carrier: {c.carrier_status}</Badge>}
        </div>
      </div>
      <dl className="facts">
        <div><dt>Advisor</dt><dd>{c.advisor_name}</dd></div>
        <div><dt>Product</dt><dd>{c.product_type.toUpperCase()} ({c.product_line})</dd></div>
        <div><dt>Partner ref</dt><dd className="mono">{c.partner_ref ?? "—"}</dd></div>
        <div><dt>Data version</dt><dd>{c.data_version}</dd></div>
        <div><dt>Submitted</dt><dd>{formatDate(c.submitted_at, true)}</dd></div>
      </dl>
      {c.submit_override_reason && (
        <div className="banner banner-warning">Submitted with override: {c.submit_override_reason}</div>
      )}

      <ErrorBanner error={action.error} />
      {notice && <div className="banner banner-info">{notice}</div>}

      <div className="grid-2">
        <div className="stack">
          <Card
            title="NIGO readiness"
            testId="readiness-card"
            actions={
              can("rules:run") && (
                <button className="btn btn-primary" onClick={runCheck} disabled={action.busy} data-testid="run-check">
                  Run readiness check
                </button>
              )
            }
          >
            {!r ? (
              <Empty>No readiness check yet.</Empty>
            ) : (
              <>
                <div className="row between">
                  <ScoreDial score={r.score} blockers={r.blockers} warnings={r.warnings} />
                  <div className="small muted right">
                    {r.rule_sets.map((s) => `${s.name} v${s.version}`).join(", ")}
                    <br />
                    engine {r.engine_version} · {formatDate(r.created_at, true)}
                  </div>
                </div>
                {!r.is_current && (
                  <div className="banner banner-warning">The case or rules changed since this check. Run it again.</div>
                )}
                <FindingsList findings={r.findings} />
                <div className="row gap wrap">
                  {can("task:manage") && r.findings.length > 0 && (
                    <button className="btn" onClick={createTasks} disabled={action.busy}>
                      Create fix tasks
                    </button>
                  )}
                  {can("ai:request") && r.findings.length > 0 && (
                    <>
                      <button
                        className="btn btn-ai"
                        onClick={() => runAI("nigo_explain")}
                        disabled={action.busy}
                        data-testid="ai-explain"
                      >
                        Explain with AI
                      </button>
                      <button className="btn btn-ai" onClick={() => runAI("agent_message")} disabled={action.busy}>
                        Draft agent message
                      </button>
                    </>
                  )}
                </div>
              </>
            )}
            {nigoJobs.map((j) => (
              <AIOutputCard
                key={j.id}
                job={j}
                canDispose={can("ai:dispose")}
                onAccept={(job) => dispose(job)}
                onDismiss={(job, reason) => dispose(job, reason)}
              />
            ))}
          </Card>

          {can("case:submit") && submittable && (
            <Card title="Submit" testId="submit-card">
              <p className="small muted">
                Submission marks the case in good order in LifeAnnx. It does not send anything to the carrier.
                Open blockers prevent submission
                {can("case:submit_override") ? " unless you record an override reason." : "."}
              </p>
              {can("case:submit_override") && (
                <>
                  <label htmlFor="override">Override reason (only needed when blockers are open)</label>
                  <textarea id="override" rows={2} value={override} onChange={(e) => setOverride(e.target.value)} />
                </>
              )}
              <button className="btn btn-primary" onClick={submit} disabled={action.busy}>
                Submit case
              </button>
            </Card>
          )}

          {c.product_line === "annuity" && (
            <Card title="Best-interest review">
              {review.data ? (
                <p>
                  Review <StatusBadge status={review.data.status} />{" "}
                  <Link to={`/reviews/${review.data.id}`} data-testid="open-review">
                    Open review
                  </Link>
                </p>
              ) : can("review:edit") ? (
                <button className="btn" onClick={startReview} disabled={action.busy}>
                  Start best-interest review
                </button>
              ) : (
                <Empty>No review started.</Empty>
              )}
            </Card>
          )}
        </div>

        <div className="stack">
          <Card title="Requirements">
            {!reqs.data?.length ? (
              <Empty>No requirements.</Empty>
            ) : (
              <table className="table compact">
                <thead>
                  <tr><th>Requirement</th><th>Status</th><th>Due</th><th>Days open</th></tr>
                </thead>
                <tbody>
                  {reqs.data.map((q) => (
                    <tr key={q.id}>
                      <td>
                        <div className="mono small">{q.code}</div>
                        {q.description}
                      </td>
                      <td>
                        <StatusBadge status={q.status} /> {q.overdue && <Badge tone="danger">overdue</Badge>}
                      </td>
                      <td className="small">{formatDate(q.due_at)} ({q.sla_days}d SLA)</td>
                      <td>{q.days_open}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>

          <Card title="Tasks">
            {!tasks.data?.length ? (
              <Empty>No tasks.</Empty>
            ) : (
              <ul className="tasks">
                {tasks.data.map((t) => (
                  <li key={t.id} className={t.status !== "open" ? "done" : ""}>
                    <div className="row between">
                      <span>{t.title}</span>
                      {t.status === "open" && can("task:manage") ? (
                        <button
                          className="btn btn-small"
                          onClick={() =>
                            action.run(async () => {
                              await api.updateTask(caseId, t.id, "done");
                              await Promise.all([tasks.reload(), timeline.reload()]);
                            })
                          }
                        >
                          Mark done
                        </button>
                      ) : (
                        <StatusBadge status={t.status} />
                      )}
                    </div>
                    <div className="small muted">
                      {t.detail} {t.owner_role && `· owner: ${t.owner_role.replace("_", " ")}`}
                      {t.assignee_user_id === me?.user_id && " · assigned to you"}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Timeline">
            <Timeline events={timeline.data ?? []} />
          </Card>
        </div>
      </div>
    </div>
  );
}
