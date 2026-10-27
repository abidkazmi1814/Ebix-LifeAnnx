import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ValidationState } from "../../api/types";
import { ValidationResult } from "./ValidationPanel";

const base: ValidationState = {
  can_submit: false,
  submit_blocked_because: "validation found 2 error(s)",
  documents: [],
  latest: {
    id: "r1",
    data_version: 4,
    passed: false,
    errors: [
      { code: "PROD-PREM-MIN", source: "carrier_profile", field: "payments.premium", section: "payments", message: "Premium is below the product minimum" },
      { code: "RST-AVAILABILITY", source: "firm_restriction", field: "application.state", section: "application", message: "new business is not available in MT" },
    ],
    warnings: [
      { code: "SUIT-TIME_HORIZON-WARN", source: "suitability", field: "questions.answers.TIME_HORIZON", section: "questions", message: "for reviewer attention" },
    ],
    suitability_score: 5,
    review_required: false,
    review: { stop: null, reasons: [], groups: [], skipped_carrier_rules: [] },
    rule_versions: {},
    facts_hash: "x",
    validated_on: "2026-10-27",
    created_at: "2026-10-27T10:00:00Z",
    actor_name: "Alex Rivera",
  },
};

describe("ValidationResult (US-05)", () => {
  it("names the source of each error and links it to its wizard section (AC-VAL-02)", () => {
    const onGoTo = vi.fn();
    render(<ValidationResult state={base} onGoTo={onGoTo} />);
    const errors = within(screen.getByTestId("errors"));
    expect(errors.getByText("Carrier rule")).toBeInTheDocument();
    expect(errors.getByText("Firm restriction")).toBeInTheDocument();
    fireEvent.click(errors.getByRole("button", { name: /payments\.premium/ }));
    expect(onGoTo).toHaveBeenCalledWith("payments");
    expect(errors.queryByRole("button", { name: /application\.state/ })).toBeNull(); // state is fixed: no link
    expect(screen.getByTestId("submit-state")).toHaveTextContent("Not ready to submit: validation found 2 error(s)");
  });

  it("shows ready to submit when only warnings remain, with the review stop (AC-VAL-03, AC-VAL-05a)", () => {
    render(
      <ValidationResult
        state={{
          ...base,
          can_submit: true,
          latest: {
            ...base.latest!,
            passed: true,
            errors: [],
            review_required: true,
            review: { stop: { id: "s", name: "Principal suitability review" }, reasons: ["AutoFail"], groups: [], skipped_carrier_rules: [] },
          },
        }}
        onGoTo={vi.fn()}
      />,
    );
    expect(screen.getByText("passed")).toBeInTheDocument();
    expect(screen.getByTestId("submit-state")).toHaveTextContent("Ready to submit");
    expect(screen.getByText(/review stop: Principal suitability review/)).toBeInTheDocument();
    expect(screen.queryByTestId("errors")).toBeNull();
    expect(within(screen.getByTestId("warnings")).getByText("Suitability")).toBeInTheDocument();
  });
});
