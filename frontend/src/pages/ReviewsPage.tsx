import { Link } from "react-router-dom";
import { useApi } from "../auth";
import { Card, Empty, ErrorBanner, StatusBadge, formatDate, useLoad } from "../components/ui";

export function ReviewsPage() {
  const api = useApi();
  const { data, error } = useLoad(() => api.reviewQueue(), [api]);
  return (
    <Card title="Best-interest reviews">
      <ErrorBanner error={error} />
      {!data?.length ? (
        <Empty>No reviews.</Empty>
      ) : (
        <table className="table" data-testid="review-queue">
          <thead>
            <tr><th>Case</th><th>Product</th><th>Advisor</th><th>Status</th><th>Open blockers</th><th>Submitted</th></tr>
          </thead>
          <tbody>
            {data.map((r) => (
              <tr key={r.id}>
                <td><Link to={`/reviews/${r.id}`} className="mono strong">{r.case_number}</Link></td>
                <td>{r.product_name}</td>
                <td>{r.advisor_name}</td>
                <td><StatusBadge status={r.status} /></td>
                <td>{r.open_blockers}</td>
                <td className="small">{formatDate(r.submitted_at, true)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}
