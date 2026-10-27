import type { CaseEvent } from "../api/types";
import { Badge, Empty, formatDate } from "./ui";

const SOURCE_TONE: Record<string, string> = {
  user: "neutral",
  rules: "info",
  ai: "ai",
  import: "warning",
  system: "neutral",
};

export function Timeline({ events }: { events: CaseEvent[] }) {
  if (!events.length) return <Empty>No events yet.</Empty>;
  return (
    <ol className="timeline" data-testid="timeline">
      {events.map((e) => (
        <li key={e.id}>
          <div className="timeline-when small muted">{formatDate(e.occurred_at, true)}</div>
          <div>
            <Badge tone={SOURCE_TONE[e.source] ?? "neutral"}>{e.source}</Badge> {e.summary}
          </div>
        </li>
      ))}
    </ol>
  );
}
