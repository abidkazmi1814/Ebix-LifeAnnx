import { useState, type FormEvent } from "react";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type {
  AnswerOption,
  Question,
  QuestionGroup,
  QuestionInput,
  SuitabilityConfig,
  SuitabilityResult,
} from "../../api/types";
import { useApi } from "../../auth";

const FLAG_TONE: Record<string, string> = { auto_fail: "danger", warning: "warning", none: "neutral" };
const FLAG_LABEL: Record<string, string> = { auto_fail: "AutoFail", warning: "Warning", none: "" };

export function SuitabilityPage() {
  const api = useApi();
  const config = useLoad(() => api.suitabilityConfig(), [api]);
  const [tab, setTab] = useState("questions");
  const tabs = [
    { id: "questions", label: "Questions and groups" },
    { id: "stop", label: "Review stop" },
    { id: "tryout", label: "Try out scoring" },
    { id: "history", label: "History" },
  ];

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Suitability</h1>
          <div className="muted small">
            Scored questions with AutoFail and Warning answers, grouped with score thresholds, routing cases to the
            review stop (US-17)
          </div>
        </div>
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
      <ErrorBanner error={config.error} />
      {config.data && tab === "questions" && <QuestionsPanel config={config.data} reload={config.reload} />}
      {config.data && tab === "stop" && <StopPanel config={config.data} reload={config.reload} />}
      {config.data && tab === "tryout" && <TryOutPanel config={config.data} />}
      {tab === "history" && <HistoryPanel />}
    </div>
  );
}

// ---------------------------------------------------------------- questions and groups

function QuestionsPanel({ config, reload }: { config: SuitabilityConfig; reload: () => Promise<void> }) {
  const api = useApi();
  const action = useAction();
  const [editing, setEditing] = useState<{ group: QuestionGroup; question?: Question } | null>(null);
  const [group, setGroup] = useState({ code: "", name: "", threshold: "" });

  const act = (fn: () => Promise<unknown>) =>
    action.run(async () => {
      await fn();
      await reload();
    });

  const addGroup = (e: FormEvent) => {
    e.preventDefault();
    void act(async () => {
      await api.createQuestionGroup({
        code: group.code,
        name: group.name,
        threshold: group.threshold === "" ? null : Number(group.threshold),
      });
      setGroup({ code: "", name: "", threshold: "" });
    });
  };

  return (
    <div className="grid-2">
      <div className="stack">
        <ErrorBanner error={action.error} />
        {config.groups.map((g) => (
          <Card
            key={g.id}
            title={`${g.name}${g.active ? "" : " (retired)"}`}
            testId="question-group"
            actions={
              <div className="row gap">
                <ThresholdEditor group={g} busy={action.busy} onSave={(body) => act(() => api.updateQuestionGroup(g.id, body))} />
                <button
                  className="btn btn-small"
                  disabled={action.busy}
                  onClick={() => void act(() => api.updateQuestionGroup(g.id, { active: !g.active }))}
                >
                  {g.active ? "Retire" : "Reactivate"}
                </button>
              </div>
            }
          >
            <div className="small muted">
              <span className="mono">{g.code}</span> · v{g.version} ·{" "}
              {g.threshold === null ? "no score routing" : `routes to review when the score is above ${g.threshold}`}
            </div>
            {g.questions.length === 0 && <Empty>No questions yet.</Empty>}
            <ol className="role-list">
              {g.questions.map((q) => (
                <QuestionItem
                  key={q.id}
                  q={q}
                  busy={action.busy}
                  onEdit={() => setEditing({ group: g, question: q })}
                  onToggle={() => void act(() => api.updateQuestion(q.id, { active: !q.active }))}
                />
              ))}
            </ol>
            {g.active && (
              <button className="btn btn-small" onClick={() => setEditing({ group: g })}>
                Add question
              </button>
            )}
          </Card>
        ))}
        <Card title="New question group">
          <form className="form-grid" onSubmit={addGroup} aria-label="New question group">
            <label>
              <span>Code</span>
              <input
                required
                pattern="[A-Za-z][A-Za-z0-9_]{1,39}"
                value={group.code}
                onChange={(e) => setGroup({ ...group, code: e.target.value.toUpperCase() })}
              />
            </label>
            <label>
              <span>Name</span>
              <input required minLength={2} value={group.name} onChange={(e) => setGroup({ ...group, name: e.target.value })} />
            </label>
            <label>
              <span>Threshold (empty = none)</span>
              <input
                type="number"
                min={0}
                value={group.threshold}
                onChange={(e) => setGroup({ ...group, threshold: e.target.value })}
              />
            </label>
            <div className="row" style={{ alignItems: "end" }}>
              <button className="btn btn-primary" disabled={action.busy}>
                Add group
              </button>
            </div>
          </form>
        </Card>
      </div>
      {editing ? (
        <QuestionForm
          key={editing.question?.id ?? `new-${editing.group.id}`}
          config={config}
          group={editing.group}
          question={editing.question}
          onDone={() => {
            setEditing(null);
            void reload();
          }}
          onCancel={() => setEditing(null)}
        />
      ) : (
        <Card title="Question">
          <Empty>Choose "Add question" or "Edit" on a question.</Empty>
          <h4>Rules that apply</h4>
          <ul className="plain small">
            {Object.entries(config.rules).map(([id, text]) => (
              <li key={id}>
                <span className="mono strong">{id}</span> {text}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

function ThresholdEditor({
  group,
  busy,
  onSave,
}: {
  group: QuestionGroup;
  busy: boolean;
  onSave: (body: Record<string, unknown>) => Promise<unknown>;
}) {
  const [value, setValue] = useState(group.threshold === null ? "" : String(group.threshold));
  const changed = value !== (group.threshold === null ? "" : String(group.threshold));
  return (
    <span className="row gap small">
      <input
        type="number"
        min={0}
        aria-label={`Threshold for ${group.name}`}
        style={{ width: 70 }}
        value={value}
        onChange={(e) => setValue(e.target.value)}
      />
      <button
        className="btn btn-small"
        disabled={busy || !changed}
        onClick={() => void onSave(value === "" ? { clear_threshold: true } : { threshold: Number(value) })}
      >
        Set threshold
      </button>
    </span>
  );
}

function QuestionItem({ q, busy, onEdit, onToggle }: { q: Question; busy: boolean; onEdit: () => void; onToggle: () => void }) {
  return (
    <li data-testid="question">
      <div className="row between wrap">
        <div>
          <span className="mono small muted">{q.code}</span> <span className="strong">{q.text}</span>
          {!q.active && <Badge tone="neutral">retired</Badge>}
        </div>
        <div className="row gap">
          <button className="btn btn-small" onClick={onEdit} disabled={!q.active}>
            Edit
          </button>
          <button className="btn btn-small" onClick={onToggle} disabled={busy}>
            {q.active ? "Retire" : "Reactivate"}
          </button>
        </div>
      </div>
      <div className="small muted">
        {q.kind === "multi_choice" ? "several answers" : "one answer"} ·{" "}
        {q.required_condition ? "required when the condition holds" : q.required ? "required" : "optional"} · v
        {q.version}
      </div>
      {q.display_condition && (
        <div className="small">
          Shown when <code>{describeCondition(q.display_condition)}</code>
        </div>
      )}
      <OptionBadges options={q.options} />
    </li>
  );
}

export function OptionBadges({ options }: { options: AnswerOption[] }) {
  return (
    <div className="badges">
      {options.map((o) => (
        <span key={o.code} className="assignment">
          {o.label} <span className="muted">· {o.score}</span>
          {o.flag !== "none" && <Badge tone={FLAG_TONE[o.flag]}>{FLAG_LABEL[o.flag]}</Badge>}
        </span>
      ))}
    </div>
  );
}

/** Short text for a simple condition, e.g. {">=":[{"var":"owner.age"},75]} → "owner.age >= 75"; else JSON. */
export function describeCondition(expr: Record<string, unknown>): string {
  const [op, args] = Object.entries(expr)[0] ?? [];
  if (Array.isArray(args) && args.length === 2) {
    const side = (a: unknown) =>
      a && typeof a === "object" && "var" in (a as object)
        ? String(([] as unknown[]).concat((a as { var: unknown }).var)[0])
        : JSON.stringify(a);
    if (["==", "!=", ">", ">=", "<", "<="].includes(op)) return `${side(args[0])} ${op} ${side(args[1])}`;
  }
  return JSON.stringify(expr);
}

const emptyOption = (): AnswerOption => ({ code: "", label: "", score: 0, flag: "none" });

function QuestionForm({
  config,
  group,
  question,
  onDone,
  onCancel,
}: {
  config: SuitabilityConfig;
  group: QuestionGroup;
  question?: Question;
  onDone: () => void;
  onCancel: () => void;
}) {
  const api = useApi();
  const action = useAction();
  const [form, setForm] = useState<QuestionInput>(
    question
      ? { ...question, note: "" }
      : {
          group_id: group.id,
          code: "",
          text: "",
          help_text: "",
          kind: "single_choice",
          options: [emptyOption(), emptyOption()],
          required: true,
          display_condition: null,
          required_condition: null,
          note: "",
        },
  );
  const [condition, setCondition] = useState(question?.display_condition ? JSON.stringify(question.display_condition) : "");
  const [conditionError, setConditionError] = useState("");

  const setOption = (i: number, patch: Partial<AnswerOption>) =>
    setForm({ ...form, options: form.options.map((o, j) => (i === j ? { ...o, ...patch } : o)) });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    let display: Record<string, unknown> | null = null;
    if (condition.trim()) {
      try {
        display = JSON.parse(condition);
      } catch {
        setConditionError("The condition is not valid JSON.");
        return;
      }
    }
    setConditionError("");
    void action.run(async () => {
      if (question) {
        const { text, help_text, kind, options, required, note } = form;
        await api.updateQuestion(question.id, { text, help_text, kind, options, required, note, display_condition: display });
      } else {
        await api.createQuestion({ ...form, display_condition: display });
      }
      onDone();
    });
  };

  return (
    <Card title={question ? `Edit ${question.code}` : `New question in ${group.name}`} testId="question-form">
      <ErrorBanner error={action.error} />
      <form onSubmit={submit} aria-label="Question">
        <div className="form-grid">
          {!question && (
            <label>
              <span>Code (answers are stored under it)</span>
              <input
                required
                pattern="[A-Za-z][A-Za-z0-9_]{1,39}"
                value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })}
              />
            </label>
          )}
          <label>
            <span>Answers</span>
            <select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as QuestionInput["kind"] })}>
              <option value="single_choice">one answer</option>
              <option value="multi_choice">several answers</option>
            </select>
          </label>
          <label className="row gap" style={{ alignItems: "end" }}>
            <input type="checkbox" checked={form.required} onChange={(e) => setForm({ ...form, required: e.target.checked })} />
            Required when shown
          </label>
        </div>
        <label>
          <span className="small">Question</span>
          <input required minLength={3} value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} />
        </label>

        <h4>Answer options</h4>
        <table className="table compact">
          <thead>
            <tr>
              <th>Code</th>
              <th>Label</th>
              <th>Score</th>
              <th>Flag</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {form.options.map((o, i) => (
              <tr key={i} data-testid="option-row">
                <td>
                  <input
                    aria-label={`Option ${i + 1} code`}
                    required
                    value={o.code}
                    onChange={(e) => setOption(i, { code: e.target.value.toLowerCase() })}
                  />
                </td>
                <td>
                  <input aria-label={`Option ${i + 1} label`} required value={o.label} onChange={(e) => setOption(i, { label: e.target.value })} />
                </td>
                <td>
                  <input
                    aria-label={`Option ${i + 1} score`}
                    type="number"
                    min={0}
                    style={{ width: 70 }}
                    value={o.score}
                    onChange={(e) => setOption(i, { score: Number(e.target.value) })}
                  />
                </td>
                <td>
                  <select
                    aria-label={`Option ${i + 1} flag`}
                    value={o.flag}
                    onChange={(e) => setOption(i, { flag: e.target.value as AnswerOption["flag"] })}
                  >
                    <option value="none">none</option>
                    <option value="warning">Warning</option>
                    <option value="auto_fail">AutoFail</option>
                  </select>
                </td>
                <td>
                  <button
                    type="button"
                    className="link-btn"
                    aria-label={`Remove option ${i + 1}`}
                    onClick={() => setForm({ ...form, options: form.options.filter((_, j) => j !== i) })}
                  >
                    ×
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <button type="button" className="btn btn-small" onClick={() => setForm({ ...form, options: [...form.options, emptyOption()] })}>
          Add option
        </button>

        <h4>Display condition (optional)</h4>
        <p className="small muted">
          JSON-logic, for example <code>{'{">=": [{"var": "owner.age"}, 75]}'}</code> or{" "}
          <code>{'{"==": [{"var": "answers.IS_REPLACEMENT"}, "yes"]}'}</code>. Facts:{" "}
          {Object.keys(config.facts).join(", ")}, or answers to earlier questions.
        </p>
        <textarea
          aria-label="Display condition"
          rows={2}
          value={condition}
          onChange={(e) => setCondition(e.target.value)}
          style={{ width: "100%", fontFamily: "monospace" }}
        />
        {conditionError && <div className="error-list">{conditionError}</div>}
        <label>
          <span className="small">Reason for the change (kept in history)</span>
          <input value={form.note ?? ""} maxLength={300} onChange={(e) => setForm({ ...form, note: e.target.value })} />
        </label>
        <div className="row gap action-bar">
          <button className="btn btn-primary" disabled={action.busy}>
            {question ? "Save new version" : "Add question"}
          </button>
          <button type="button" className="btn" onClick={onCancel}>
            Cancel
          </button>
        </div>
      </form>
    </Card>
  );
}

// ---------------------------------------------------------------- review stop

function StopPanel({ config, reload }: { config: SuitabilityConfig; reload: () => Promise<void> }) {
  const api = useApi();
  const action = useAction();
  const [form, setForm] = useState({ code: "", name: "", description: "" });
  const act = (fn: () => Promise<unknown>) =>
    action.run(async () => {
      await fn();
      await reload();
    });

  return (
    <div className="grid-2">
      <Card title="Review stops" testId="review-stops">
        <p className="small muted">The MVP has one active review stop (LA-REV-07). Routed cases wait there for a reviewer.</p>
        <ErrorBanner error={action.error} />
        {config.review_stops.length === 0 && <Empty>No review stop yet: cases that need review cannot be routed.</Empty>}
        <ul className="role-list">
          {config.review_stops.map((s) => (
            <li key={s.id}>
              <div className="row between wrap">
                <div>
                  <span className="strong">{s.name}</span> <span className="mono small muted">{s.code}</span>{" "}
                  <Badge tone={s.active ? "success" : "neutral"}>{s.active ? "active" : "retired"}</Badge>
                </div>
                <button
                  className="btn btn-small"
                  disabled={action.busy}
                  onClick={() => void act(() => api.updateReviewStop(s.id, { active: !s.active }))}
                >
                  {s.active ? "Retire" : "Reactivate"}
                </button>
              </div>
              <div className="small muted">{s.description}</div>
            </li>
          ))}
        </ul>
      </Card>
      <Card title="New review stop">
        <form
          className="form-grid"
          aria-label="New review stop"
          onSubmit={(e) => {
            e.preventDefault();
            void act(async () => {
              await api.createReviewStop(form);
              setForm({ code: "", name: "", description: "" });
            });
          }}
        >
          <label>
            <span>Code</span>
            <input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} />
          </label>
          <label>
            <span>Name</span>
            <input required minLength={2} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </label>
          <label>
            <span>Description</span>
            <input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </label>
          <div className="row" style={{ alignItems: "end" }}>
            <button className="btn btn-primary" disabled={action.busy}>
              Add stop
            </button>
          </div>
        </form>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- try-out

function TryOutPanel({ config }: { config: SuitabilityConfig }) {
  const api = useApi();
  const action = useAction();
  const [ownerAge, setOwnerAge] = useState("65");
  const [answers, setAnswers] = useState<Record<string, string | string[]>>({});
  const [result, setResult] = useState<SuitabilityResult | null>(null);
  const active = config.groups.filter((g) => g.active);

  const run = (next = answers) =>
    action.run(async () =>
      setResult(await api.evaluateSuitability({ facts: { "owner.age": Number(ownerAge) }, answers: next })),
    );
  const answer = (q: Question, value: string | string[]) => {
    const next = { ...answers, [q.code]: value };
    setAnswers(next);
    void run(next);
  };

  return (
    <div className="grid-2">
      <Card title="Answers" testId="tryout">
        <p className="small muted">Nothing is saved. Questions hidden by a condition are greyed out after scoring.</p>
        <label className="row gap">
          <span className="small">Owner age</span>
          <input type="number" min={0} max={120} style={{ width: 80 }} value={ownerAge} onChange={(e) => setOwnerAge(e.target.value)} />
          <button className="btn btn-small" onClick={() => void run()}>
            Score
          </button>
        </label>
        {active.map((g) => (
          <fieldset key={g.id} className="action-group">
            <legend>{g.name}</legend>
            {g.questions
              .filter((q) => q.active)
              .map((q) => {
                const hidden = result !== null && !result.shown.includes(q.code);
                return (
                  <div key={q.id} className={hidden ? "muted" : ""} data-testid="tryout-question">
                    <div className="small strong">
                      {q.text} {hidden && <span className="small">(hidden)</span>}
                    </div>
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
                                if (q.kind !== "multi_choice") return answer(q, o.code);
                                const list = Array.isArray(current) ? current : [];
                                answer(q, e.target.checked ? [...list, o.code] : list.filter((c) => c !== o.code));
                              }}
                            />{" "}
                            {o.label}
                          </label>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
          </fieldset>
        ))}
      </Card>
      <Card title="Result">
        <ErrorBanner error={action.error} />
        {result ? <ScoreResult result={result} /> : <Empty>Answer a question or choose Score.</Empty>}
      </Card>
    </div>
  );
}

export function ScoreResult({ result }: { result: SuitabilityResult }) {
  return (
    <div data-testid="score-result">
      <div className="row between">
        <div>
          Case score <span className="strong" data-testid="case-score">{result.score}</span>
        </div>
        {result.review_required ? (
          <Badge tone="warning" testId="routing">
            review required{result.review_stop ? ` · ${result.review_stop.name}` : ""}
          </Badge>
        ) : (
          <Badge tone="success" testId="routing">
            no review stop
          </Badge>
        )}
      </div>
      <table className="table compact">
        <thead>
          <tr>
            <th>Group</th>
            <th>Score</th>
            <th>Threshold</th>
          </tr>
        </thead>
        <tbody>
          {result.groups.map((g) => (
            <tr key={g.code}>
              <td>{g.name}</td>
              <td className={g.routes ? "warn-text" : ""}>{g.score}</td>
              <td>{g.threshold ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {result.reasons.length > 0 && (
        <>
          <h4>Why</h4>
          <ul className="plain small" data-testid="reasons">
            {result.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </>
      )}
      {result.warnings.length > 0 && (
        <>
          <h4>Warnings for the reviewer</h4>
          <ul className="plain small" data-testid="warnings">
            {result.warnings.map((w) => (
              <li key={w.question_code}>
                <Badge tone="warning">Warning</Badge> {w.question} — {w.answer}
              </li>
            ))}
          </ul>
        </>
      )}
      {result.errors.length > 0 && (
        <ul className="error-list" data-testid="validation-errors">
          {result.errors.map((e, i) => (
            <li key={i}>
              <code>{e.question_code}</code> {e.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- history

function HistoryPanel() {
  const api = useApi();
  const rows = useLoad(() => api.suitabilityHistory(), [api]);
  return (
    <Card title="Configuration history" testId="suitability-history">
      <ErrorBanner error={rows.error} />
      {!rows.data?.length ? (
        <Empty>No changes yet.</Empty>
      ) : (
        <div className="table-wrap">
          <table className="table compact">
            <thead>
              <tr>
                <th>When</th>
                <th>Item</th>
                <th>Change</th>
                <th>By</th>
                <th>Note</th>
              </tr>
            </thead>
            <tbody>
              {rows.data.map((h) => (
                <tr key={`${h.entity_id}-${h.version}`}>
                  <td className="small">{formatDate(h.created_at, true)}</td>
                  <td className="small">
                    {h.entity_type.replace("_", " ")} <span className="mono">{String(h.snapshot.code)}</span>
                  </td>
                  <td className="small">
                    {h.action} · v{h.version}
                  </td>
                  <td className="small">{h.changed_by_name}</td>
                  <td className="small">{h.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
