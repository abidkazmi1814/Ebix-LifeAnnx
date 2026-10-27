import type { Finding } from "../api/types";
import { SeverityBadge } from "./ui";

const ORDER: Record<string, number> = { blocker: 0, warning: 1, info: 2 };

export function FindingsList({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) {
    return (
      <p className="empty" data-testid="findings-empty">
        No findings. The case passed every active rule.
      </p>
    );
  }
  const sorted = [...findings].sort(
    (a, b) => ORDER[a.severity] - ORDER[b.severity] || a.rule_code.localeCompare(b.rule_code),
  );
  return (
    <ul className="findings" data-testid="findings-list">
      {sorted.map((f) => (
        <li key={`${f.rule_code}:${f.field}`} className={`finding finding-${f.severity}`} data-testid="finding">
          <div className="finding-head">
            <SeverityBadge severity={f.severity} />
            <span className="mono strong">{f.rule_code}</span>
            <span className="muted small">v{f.rule_version}</span>
            <span className="muted small mono">{f.field}</span>
            <span className="owner small">Owner: {f.owner.replace("_", " ")}</span>
          </div>
          <p className="finding-msg">{f.message}</p>
          <p className="finding-fix">
            <span className="muted">Fix:</span> {f.fix}
          </p>
        </li>
      ))}
    </ul>
  );
}

export function ScoreDial({ score, blockers, warnings }: { score: number; blockers: number; warnings: number }) {
  const tone = blockers > 0 ? "danger" : warnings > 0 ? "warning" : "success";
  return (
    <div className={`score score-${tone}`} data-testid="readiness-score">
      <div className="score-num">{score}</div>
      <div className="score-meta">
        <div>Readiness score</div>
        <div className="small">
          {blockers} blocker{blockers === 1 ? "" : "s"} · {warnings} warning{warnings === 1 ? "" : "s"}
        </div>
      </div>
    </div>
  );
}
