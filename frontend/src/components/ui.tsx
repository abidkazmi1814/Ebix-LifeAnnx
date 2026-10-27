import { useCallback, useEffect, useState, type ReactNode } from "react";
import { ApiError } from "../api/client";

export function Badge({ tone = "neutral", children, testId }: { tone?: string; children: ReactNode; testId?: string }) {
  return (
    <span className={`badge badge-${tone}`} data-testid={testId}>
      {children}
    </span>
  );
}

const STATUS_TONE: Record<string, string> = {
  draft: "neutral",
  submitted: "info",
  in_underwriting: "info",
  nigo: "danger",
  approved: "success",
  issued: "success",
  declined: "danger",
  withdrawn: "neutral",
  returned: "warning",
  closed: "neutral",
  active: "success",
  retired: "neutral",
  open: "warning",
  received: "success",
  done: "success",
};

export function StatusBadge({ status }: { status: string }) {
  return <Badge tone={STATUS_TONE[status] ?? "neutral"}>{status.replace(/_/g, " ")}</Badge>;
}

export function SeverityBadge({ severity }: { severity: string }) {
  const tone = severity === "blocker" ? "danger" : severity === "warning" ? "warning" : "neutral";
  return <Badge tone={tone}>{severity}</Badge>;
}

export function Card({ title, actions, children, testId }: {
  title?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  testId?: string;
}) {
  return (
    <section className="card" data-testid={testId}>
      {(title || actions) && (
        <header className="card-head">
          {title && <h2>{title}</h2>}
          {actions && <div className="card-actions">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function ErrorBanner({ error }: { error: unknown }) {
  if (!error) return null;
  const message = error instanceof ApiError || error instanceof Error ? error.message : String(error);
  const blockers = error instanceof ApiError ? (error.details.open_blockers as string[] | undefined) : undefined;
  return (
    <div className="banner banner-danger" role="alert">
      {message}
      {blockers && blockers.length > 0 && <div className="mono small">Open blockers: {blockers.join(", ")}</div>}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function formatDate(iso: string | null | undefined, withTime = false): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return withTime
    ? d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
    : d.toLocaleDateString(undefined, { dateStyle: "medium" });
}

/** Load data on mount and on demand. */
export function useLoad<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | undefined>(undefined);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(loader, deps); // callers list the loader's inputs in deps
  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setData(await load());
      setError(null);
    } catch (e) {
      setError(e);
    } finally {
      setLoading(false);
    }
  }, [load]);
  useEffect(() => {
    void reload();
  }, [reload]);
  return { data, error, loading, reload, setData };
}

/** Wrap an async action with busy/error state. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const run = useCallback(async <T,>(fn: () => Promise<T>): Promise<T | undefined> => {
    setBusy(true);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(e);
      return undefined;
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, error, run, setError };
}
