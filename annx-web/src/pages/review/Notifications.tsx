import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import { useApi } from "../../auth";

/** Header link with the number of unread notifications (checked every 30 seconds). */
export function NotificationBell() {
  const api = useApi();
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => {
    let live = true;
    const load = () =>
      api
        .notifications(true)
        .then((n) => live && setCount(n.length))
        .catch(() => undefined);
    void load();
    const timer = setInterval(load, 30_000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [api]);
  return (
    <Link to="/notifications" className="btn btn-small" data-testid="bell" aria-label={`Notifications${count ? `, ${count} unread` : ""}`}>
      Notifications{count ? <Badge tone="warning">{count}</Badge> : null}
    </Link>
  );
}

/** The outbox (PD-11): emails and alerts addressed to you. Nothing is actually sent. */
export function NotificationsPage() {
  const api = useApi();
  const list = useLoad(() => api.notifications(), [api]);
  const action = useAction();
  const unread = list.data?.filter((n) => !n.read).length ?? 0;
  const act = (fn: () => Promise<unknown>) =>
    action.run(async () => {
      await fn();
      await list.reload();
    });

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Notifications</h1>
          <div className="muted small">Emails and alerts addressed to you — kept here, never sent (prototype)</div>
        </div>
        <button className="btn" disabled={!unread || action.busy} onClick={() => void act(() => api.readAllNotifications())}>
          Mark all read
        </button>
      </div>
      <Card title={`${unread} unread`} testId="notifications">
        <ErrorBanner error={list.error ?? action.error} />
        {!list.data?.length ? (
          <Empty>Nothing yet.</Empty>
        ) : (
          <ul className="role-list">
            {list.data.map((n) => (
              <li key={n.id} className={n.read ? "muted" : ""} data-testid="notification">
                <div className="row between wrap">
                  <div>
                    <Badge tone={n.channel === "email" ? "info" : "neutral"}>{n.channel}</Badge>{" "}
                    <span className={n.read ? "" : "strong"}>{n.subject}</span>
                  </div>
                  <div className="row gap small">
                    <span className="muted">{formatDate(n.created_at, true)}</span>
                    {!n.read && (
                      <button className="btn btn-small" onClick={() => void act(() => api.readNotification(n.id))}>
                        Mark read
                      </button>
                    )}
                  </div>
                </div>
                <div className="small">{n.body}</div>
                <div className="small muted">
                  To {n.recipient_email}
                  {n.transaction_id && (
                    <>
                      {" "}
                      · <Link to={`/transactions/${n.transaction_id}`}>open case</Link>
                    </>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
