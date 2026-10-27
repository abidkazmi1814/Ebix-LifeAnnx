import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Finding } from "../api/types";
import { FindingsList, ScoreDial } from "./FindingsList";

const finding = (code: string, severity: Finding["severity"], extra: Partial<Finding> = {}): Finding => ({
  rule_code: code,
  rule_version: 1,
  rule_set_id: "rs-1",
  severity,
  field: `field.${code.toLowerCase()}`,
  message: `${code} message`,
  fix: `${code} fix`,
  owner: "advisor",
  ...extra,
});

describe("FindingsList", () => {
  it("lists blockers before warnings with code, version, field, message, fix and owner", () => {
    render(
      <FindingsList
        findings={[
          finding("ILLUS-VER", "warning"),
          finding("SIG-AGENT", "blocker"),
          finding("PROD-APPT", "blocker", { owner: "case_manager" }),
        ]}
      />,
    );
    const items = screen.getAllByTestId("finding");
    expect(items.map((li) => within(li).getByText(/^[A-Z]+-[A-Z]+$/).textContent)).toEqual([
      "PROD-APPT",
      "SIG-AGENT",
      "ILLUS-VER",
    ]);
    const first = items[0];
    expect(within(first).getByText("blocker")).toBeInTheDocument();
    expect(within(first).getByText("v1")).toBeInTheDocument();
    expect(within(first).getByText("field.prod-appt")).toBeInTheDocument();
    expect(within(first).getByText("PROD-APPT message")).toBeInTheDocument();
    expect(within(first).getByText("PROD-APPT fix")).toBeInTheDocument();
    expect(within(first).getByText("Owner: case manager")).toBeInTheDocument();
    expect(within(items[2]).getByText("warning")).toBeInTheDocument();
  });

  it("shows an empty state when the case passed every rule", () => {
    render(<FindingsList findings={[]} />);
    expect(screen.getByTestId("findings-empty")).toHaveTextContent("passed every active rule");
    expect(screen.queryByTestId("findings-list")).not.toBeInTheDocument();
  });

  it("shows the score with blocker and warning counts", () => {
    render(<ScoreDial score={40} blockers={3} warnings={1} />);
    const dial = screen.getByTestId("readiness-score");
    expect(dial).toHaveTextContent("40");
    expect(dial).toHaveTextContent("3 blockers · 1 warning");
    expect(dial).toHaveClass("score-danger");
  });
});
