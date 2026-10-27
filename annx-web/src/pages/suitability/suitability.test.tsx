import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { SuitabilityResult } from "../../api/types";
import { visibleNav } from "../../nav";
import { OptionBadges, ScoreResult, describeCondition } from "./SuitabilityPage";

describe("navigation", () => {
  it("shows Suitability only with suitability.manage", () => {
    const labels = (actions: string[]) => visibleNav((a) => actions.includes(a)).map((i) => i.label);
    expect(labels(["suitability.manage"])).toEqual(["Home", "Suitability"]);
    expect(labels(["transaction.create"])).toEqual(["Home", "Status of Business"]);
  });
});

describe("describeCondition", () => {
  it("reads simple comparisons and falls back to JSON", () => {
    expect(describeCondition({ ">=": [{ var: "owner.age" }, 75] })).toBe("owner.age >= 75");
    expect(describeCondition({ "==": [{ var: "answers.IS_REPLACEMENT" }, "yes"] })).toBe('answers.IS_REPLACEMENT == "yes"');
    expect(describeCondition({ and: [true] })).toBe('{"and":[true]}');
  });
});

describe("OptionBadges", () => {
  it("shows each answer's score and its AutoFail or Warning flag", () => {
    render(
      <OptionBadges
        options={[
          { code: "no", label: "No", score: 0, flag: "none" },
          { code: "yes", label: "Yes", score: 3, flag: "auto_fail" },
          { code: "maybe", label: "Maybe", score: 1, flag: "warning" },
        ]}
      />,
    );
    expect(screen.getByText("AutoFail")).toBeInTheDocument();
    expect(screen.getByText("Warning")).toBeInTheDocument();
    expect(screen.queryAllByText(/AutoFail|Warning/)).toHaveLength(2);
  });
});

const result: SuitabilityResult = {
  score: 7,
  groups: [
    { code: "PROFILE", name: "Investor profile", score: 5, threshold: 5, routes: false },
    { code: "REPLACEMENT", name: "Replacement", score: 2, threshold: 2, routes: false },
  ],
  auto_fail: [],
  warnings: [{ question_code: "TIME_HORIZON", question: "When might the client need this money?", answer: "Within 3 years", flag: "warning" }],
  errors: [],
  shown: ["RISK_TOLERANCE", "TIME_HORIZON"],
  review_required: false,
  review_stop: null,
  reasons: [],
};

describe("ScoreResult (US-17)", () => {
  it("shows no review when no group is above its threshold, with warnings for the reviewer", () => {
    render(<ScoreResult result={result} />);
    expect(screen.getByTestId("case-score")).toHaveTextContent("7");
    expect(screen.getByTestId("routing")).toHaveTextContent("no review stop");
    expect(within(screen.getByTestId("warnings")).getByText(/Within 3 years/)).toBeInTheDocument();
  });

  it("shows the review stop and the reasons when review is required", () => {
    render(
      <ScoreResult
        result={{
          ...result,
          review_required: true,
          review_stop: { id: "s", code: "SUITABILITY", name: "Principal suitability review", description: "", active: true, version: 1 },
          reasons: ["answer 'Yes' to “Surrender charge?” is flagged AutoFail"],
        }}
      />,
    );
    expect(screen.getByTestId("routing")).toHaveTextContent("review required · Principal suitability review");
    expect(screen.getByTestId("reasons")).toHaveTextContent("flagged AutoFail");
  });
});
