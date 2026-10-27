import { Badge } from "@lifeannx/components/ui";
import type { FieldError, HistoryEntry, ProfileStatus } from "../../api/types";

const TONE: Record<string, string> = {
  new: "neutral",
  in_process: "info",
  validation_in_process: "info",
  valid: "info",
  deploying: "info",
  ready: "info",
  scheduled: "warning",
  active: "success",
  accepted: "success",
  invalid: "danger",
  failed: "danger",
  inactive: "neutral",
};

export function ProfileBadge({ status }: { status: string }) {
  return (
    <Badge tone={TONE[status] ?? "neutral"} testId="profile-status">
      {status.replace(/_/g, " ")}
    </Badge>
  );
}

export const ENVIRONMENTS = ["test", "preprod", "prod"] as const;

/** Which actions the onboarding screen offers for a product profile in a given status (mirrors the backend rules). */
export function productActions(status: ProfileStatus, environment: string) {
  const deployed = status === "ready" || status === "scheduled" || status === "active";
  return {
    activate: status === "ready" || status === "scheduled",
    retire: deployed,
    promote: deployed && environment !== "prod",
  };
}

export function ErrorList({ errors }: { errors: FieldError[] }) {
  if (!errors.length) return null;
  return (
    <ul className="error-list" data-testid="validation-errors">
      {errors.map((e, i) => (
        <li key={i}>
          {e.field && <code>{e.field}</code>} {e.message}
        </li>
      ))}
    </ul>
  );
}

export function StatusHistory({ history }: { history: HistoryEntry[] }) {
  return (
    <ol className="status-history" data-testid="status-history">
      {history.map((h, i) => (
        <li key={i}>
          <ProfileBadge status={h.to_status} />
          <span className="small muted"> {new Date(h.created_at).toLocaleString()}</span>
          {h.note && <span className="small"> · {h.note}</span>}
        </li>
      ))}
    </ol>
  );
}
