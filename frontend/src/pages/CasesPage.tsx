import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi, useAuth } from "../auth";
import { Badge, Card, Empty, ErrorBanner, StatusBadge, formatDate, useLoad } from "../components/ui";

export function CasesPage() {
  const api = useApi();
  const { me } = useAuth();
  const [q, setQ] = useState("");
  const { data, error, loading } = useLoad(() => api.listCases(q || undefined), [api, q]);

  return (
    <Card
      title={me?.role === "advisor" ? "My cases" : "Cases"}
      actions={
        <input
          className="search"
          placeholder="Search case # or partner ref"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          aria-label="Search cases"
        />
      }
    >
      <ErrorBanner error={error} />
      {loading && !data ? (
        <p className="muted">Loading…</p>
      ) : !data?.length ? (
        <Empty>No cases.</Empty>
      ) : (
        <div className="table-wrap">
          <table className="table" data-testid="cases-table">
            <thead>
              <tr>
                <th>Case</th>
                <th>Client</th>
                <th>Product</th>
                <th>Status</th>
                <th>Advisor</th>
                <th>Requirements</th>
                <th>Tasks</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {data.map((c) => (
                <tr key={c.id}>
                  <td>
                    <Link to={`/cases/${c.id}`} className="mono strong">
                      {c.case_number}
                    </Link>
                  </td>
                  <td>{c.client_name || "—"}</td>
                  <td>
                    <div>{c.product_name || c.product_type}</div>
                    <div className="small muted">
                      {c.product_type.toUpperCase()} · {c.carrier_name}
                    </div>
                  </td>
                  <td>
                    <StatusBadge status={c.status} />
                  </td>
                  <td>{c.advisor_name}</td>
                  <td>
                    {c.open_requirements} open{" "}
                    {c.overdue_requirements > 0 && <Badge tone="danger">{c.overdue_requirements} overdue</Badge>}
                  </td>
                  <td>{c.open_tasks}</td>
                  <td className="small">{formatDate(c.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
