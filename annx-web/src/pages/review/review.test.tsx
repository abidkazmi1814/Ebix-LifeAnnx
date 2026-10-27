import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { TxDetail } from "../../api/types";
import { visibleNav } from "../../nav";
import { DashboardView } from "../Home";
import { StatusBanner } from "../transactions/Wizard";
import { DecisionList } from "./ReviewQueue";

describe("navigation", () => {
  it("shows the review queue to reviewers", () => {
    const labels = (actions: string[]) => visibleNav((a) => actions.includes(a)).map((i) => i.label);
    expect(labels(["review.queue", "status_of_business.view"])).toEqual(["Home", "Status of Business", "Review queue"]);
  });
});

const tx = (patch: Partial<TxDetail>) => ({ confirmation_number: "AX-2026-000007", returned: false, ...patch }) as TxDetail;

describe("StatusBanner (PD-01)", () => {
  it("shows the confirmation number and the next step", () => {
    const { rerender } = render(<StatusBanner tx={tx({ status: "under_review" })} />);
    expect(screen.getByTestId("status-banner")).toHaveTextContent("AX-2026-000007 · waiting at the review stop");
    rerender(<StatusBanner tx={tx({ status: "submitted" })} />);
    expect(screen.getByTestId("status-banner")).toHaveTextContent("awaiting transmission");
    rerender(<StatusBanner tx={tx({ status: "pending", returned: true })} />);
    expect(screen.getByTestId("status-banner")).toHaveTextContent("Declined at review");
    rerender(<StatusBanner tx={tx({ status: "pending" })} />);
    expect(screen.queryByTestId("status-banner")).toBeNull();
  });
});

describe("DecisionList (LA-REV-06)", () => {
  it("shows each decision with reviewer, time and comment", () => {
    render(
      <DecisionList
        decisions={[
          { id: "d1", outcome: "decline", comment: "Add the disclosure.", reviewer_id: "u", reviewer_name: "Morgan Chen", created_at: "2026-10-27T10:00:00Z" },
        ]}
      />,
    );
    expect(screen.getByTestId("decisions")).toHaveTextContent("decline Morgan Chen");
    expect(screen.getByText("Add the disclosure.")).toBeInTheDocument();
  });
});

describe("DashboardView", () => {
  it("shows tiles by role and counts by status", () => {
    render(
      <MemoryRouter>
        <DashboardView
          data={{ status_counts: { pending: 2, under_review: 1 }, my_pending: 2, review_queue: { count: 1, oldest_submitted_at: null }, recent_rejects: [], unread_notifications: 3 }}
        />
      </MemoryRouter>,
    );
    expect(screen.getAllByTestId("tile").map((t) => t.textContent)).toEqual([
      "2My pending applications",
      "1Waiting for review",
      "3Unread notifications",
    ]);
    expect(screen.getByTestId("status-counts")).toHaveTextContent("pending 2 · under review 1");
  });
});
