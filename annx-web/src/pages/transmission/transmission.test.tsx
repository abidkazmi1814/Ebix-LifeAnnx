import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { TxDetail } from "../../api/types";
import { visibleNav } from "../../nav";
import { DashboardView } from "../Home";
import { StatusBanner } from "../transactions/Wizard";
import { InboundResult } from "./TransmissionPage";

describe("navigation", () => {
  it("shows Transmission to the platform operator and to operations", () => {
    const labels = (actions: string[]) => visibleNav((a) => actions.includes(a)).map((i) => i.label);
    expect(labels(["platform.operate"])).toContain("Transmission");
    expect(labels(["report.run"])).toContain("Transmission");
    expect(labels(["transaction.create"])).not.toContain("Transmission");
  });
});

describe("InboundResult", () => {
  it("lists records that could not be applied", () => {
    render(
      <InboundResult
        file={{
          id: "f",
          filename: "rejects.json",
          sha256: "x",
          status: "processed",
          matched: 1,
          problems: [{ record: 1, message: "AX-2026-000009 is under_review, not transmitted" }],
          created_at: "2026-10-27T10:00:00Z",
        }}
      />,
    );
    expect(screen.getByTestId("inbound-result")).toHaveTextContent("1 reject(s) applied");
    expect(screen.getByText("record 2")).toBeInTheDocument();
  });
});

describe("StatusBanner after transmission (PD-07)", () => {
  it("flags a carrier reject and keeps the case transmitted", () => {
    const tx = {
      status: "transmitted",
      confirmation_number: "AX-2026-000002",
      transmitted_at: "2026-10-27T10:00:00Z",
      rejected_at: "2026-10-27T11:00:00Z",
      reject_code: "NIGO-14",
      reject_reason: "Signature date mismatch",
      returned: false,
    } as TxDetail;
    render(<StatusBanner tx={tx} />);
    expect(screen.getByTestId("status-banner")).toHaveTextContent("Rejected by carrier · AX-2026-000002 · NIGO-14");
  });
});

describe("DashboardView rejects", () => {
  it("shows the rejects tile and list", () => {
    render(
      <MemoryRouter>
        <DashboardView
          data={{
            recent_rejects: [
              { id: "t", confirmation_number: "AX-2026-000002", owner_name: "Maria Delgado", reject_code: "NIGO-14", reject_reason: "x", rejected_at: "2026-10-27T11:00:00Z" },
            ],
            unread_notifications: 0,
          }}
        />
      </MemoryRouter>,
    );
    expect(screen.getAllByTestId("tile")[0]).toHaveTextContent("1Rejected by carrier");
    expect(screen.getByTestId("rejects")).toHaveTextContent("AX-2026-000002 Maria Delgado NIGO-14");
  });
});
