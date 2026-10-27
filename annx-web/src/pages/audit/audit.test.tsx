import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { visibleNav } from "../../nav";
import { ChainResult } from "./AuditPage";

describe("navigation", () => {
  it("shows Audit to users who can view the audit log", () => {
    const labels = (actions: string[]) => visibleNav((a) => actions.includes(a)).map((i) => i.label);
    expect(labels(["audit.view"])).toEqual(["Home", "Audit"]);
  });
});

describe("ChainResult (LA-AUD-03)", () => {
  it("says the chain is intact", () => {
    render(<ChainResult check={{ ok: true, events_checked: 42, first_bad_seq: null, reason: null }} />);
    expect(screen.getByTestId("chain-result")).toHaveTextContent("All 42 events verified");
  });

  it("locates where the chain breaks", () => {
    render(<ChainResult check={{ ok: false, events_checked: 6, first_bad_seq: 7, reason: "event content does not match its hash" }} />);
    expect(screen.getByTestId("chain-result")).toHaveTextContent("Verification failed at event 7: event content does not match its hash");
  });
});
