import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Badge, Card, Empty, ErrorBanner, useLoad } from "@lifeannx/components/ui";
import type { SobQuery } from "../../api/types";
import { useApi, useAuth } from "../../auth";
import { COLUMNS, FIXED_COLUMNS, STATUSES, TxStatusBadge, nextSort, normaliseColumns } from "./common";

const COLUMNS_KEY = "status_of_business.columns";

export function StatusOfBusiness() {
  const api = useApi();
  const { can } = useAuth();
  const navigate = useNavigate();
  const [filters, setFilters] = useState<SobQuery>({ status: ["pending"], sort: "updated", order: "desc" });
  const [text, setText] = useState("");
  const [columns, setColumns] = useState<string[]>(normaliseColumns(null));
  const [choosing, setChoosing] = useState(false);

  // free-text search waits until typing pauses
  useEffect(() => {
    const t = setTimeout(() => setFilters((f) => ({ ...f, q: text.trim() || undefined })), 300);
    return () => clearTimeout(t);
  }, [text]);

  const rows = useLoad(() => api.transactions(filters), [api, filters]);
  const saved = useLoad(() => api.getSetting<{ columns: string[] }>(COLUMNS_KEY), [api]);
  useEffect(() => {
    if (saved.data?.value) setColumns(normaliseColumns(saved.data.value.columns));
  }, [saved.data]);

  const reps = useMemo(() => {
    const m = new Map<string, string>();
    for (const r of rows.data ?? []) m.set(r.rep_user_id, r.rep_name);
    return [...m.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [rows.data]);

  const toggleColumn = (id: string, on: boolean) => {
    const next = normaliseColumns(on ? [...columns, id] : columns.filter((c) => c !== id));
    setColumns(next);
    void api.putSetting(COLUMNS_KEY, { columns: next });
  };
  const toggleStatus = (s: string, on: boolean) =>
    setFilters((f) => ({ ...f, status: on ? [...(f.status ?? []), s] : (f.status ?? []).filter((x) => x !== s) }));
  const shown = COLUMNS.filter((c) => columns.includes(c.id));

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Status of Business</h1>
          <div className="muted small">Transactions in your business units (US-03)</div>
        </div>
        {can("transaction.create") && (
          <Link className="btn btn-primary" to="/transactions/new">
            New application
          </Link>
        )}
      </div>

      <Card
        title="Filters"
        actions={
          <button className="btn btn-small" onClick={() => setChoosing((c) => !c)}>
            Columns
          </button>
        }
      >
        <div className="form-grid">
          <label>
            <span>Search</span>
            <input
              aria-label="Search"
              placeholder="Owner, product, confirmation number"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </label>
          <label>
            <span>Rep</span>
            <select value={filters.rep ?? ""} onChange={(e) => setFilters({ ...filters, rep: e.target.value || undefined })}>
              <option value="">All reps</option>
              {reps.map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Created from</span>
            <input type="date" value={filters.from ?? ""} onChange={(e) => setFilters({ ...filters, from: e.target.value || undefined })} />
          </label>
          <label>
            <span>Created to</span>
            <input type="date" value={filters.to ?? ""} onChange={(e) => setFilters({ ...filters, to: e.target.value || undefined })} />
          </label>
        </div>
        <div className="badges" aria-label="Status filter">
          {STATUSES.map((s) => (
            <label key={s} className="assignment">
              <input
                type="checkbox"
                checked={(filters.status ?? []).includes(s)}
                onChange={(e) => toggleStatus(s, e.target.checked)}
              />{" "}
              {s.replace(/_/g, " ")}
            </label>
          ))}
          <span className="small muted">No status ticked = everything except deleted</span>
          <label className="assignment">
            <input
              type="checkbox"
              checked={!!filters.rejected}
              onChange={(e) => setFilters({ ...filters, rejected: e.target.checked || undefined })}
            />{" "}
            rejected by carrier only
          </label>
        </div>
        {choosing && (
          <div className="badges" data-testid="column-chooser">
            {COLUMNS.map((c) => (
              <label key={c.id} className="assignment">
                <input
                  type="checkbox"
                  disabled={FIXED_COLUMNS.includes(c.id)}
                  checked={columns.includes(c.id)}
                  onChange={(e) => toggleColumn(c.id, e.target.checked)}
                />{" "}
                {c.label}
              </label>
            ))}
            <span className="small muted">Saved for you</span>
          </div>
        )}
      </Card>

      <Card title={`Transactions (${rows.data?.length ?? 0})`} testId="sob">
        <ErrorBanner error={rows.error} />
        {!rows.data?.length ? (
          <Empty>No transactions match.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table compact">
              <thead>
                <tr>
                  {shown.map((c) => (
                    <th key={c.id}>
                      {c.sort ? (
                        <button
                          className="link-btn"
                          style={{ color: "inherit", fontWeight: 600, fontSize: "inherit" }}
                          onClick={() => setFilters({ ...filters, ...nextSort({ sort: filters.sort ?? "updated", order: filters.order ?? "desc" }, c.sort!) })}
                        >
                          {c.label}
                          {filters.sort === c.sort ? (filters.order === "asc" ? " ▲" : " ▼") : ""}
                        </button>
                      ) : (
                        c.label
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.data.map((t) => (
                  <tr key={t.id} className="clickable" onClick={() => navigate(`/transactions/${t.id}`)} data-testid="sob-row">
                    {shown.map((c) => (
                      <td key={c.id} className={c.id === "owner" ? "strong" : "small"}>
                        {c.id === "status" ? (
                          <>
                            <TxStatusBadge status={t.status} />
                            {t.rejected_at && (
                              <Badge tone="danger" testId="rejected">
                                rejected by carrier
                              </Badge>
                            )}
                          </>
                        ) : (
                          c.value(t)
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
