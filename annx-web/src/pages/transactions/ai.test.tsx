import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { AIOutput } from "../../api/types";
import { AIOutputView } from "./AIPanel";

vi.mock("../../auth", () => ({ useApi: () => ({}), useAuth: () => ({ can: () => true }) }));

const base: AIOutput = {
  id: "o1",
  transaction_id: "t1",
  task: "nigo_explanation",
  status: "succeeded",
  generated_by: "ai",
  ai_generated: true,
  label: "AI-generated draft. Assistive only.",
  output: {
    summary: "2 error(s) to address.",
    items: [{ code: "PROD-PREM-MIN", owner: "rep", explanation: "Premium too low.", fix: "Raise it." }],
    client_note: "Dear [CLIENT], …",
    sources: ["PROD-PREM-MIN"],
  },
  provider: "offline",
  model: "annx-offline-deterministic-v1",
  prompt_version: "nigo_explanation.v1",
  input_sha256: "x",
  attempts: 1,
  errors: [],
  requested_by_name: "Alex Rivera",
  created_at: "2026-10-27T10:00:00Z",
  disposition: null,
  disposition_reason: "",
  disposed_by_name: "",
  disposed_at: null,
};

describe("AIOutputView (LA-AI-06)", () => {
  it("labels AI output, cites its sources and offers accept or dismiss", () => {
    render(<AIOutputView out={base} onChanged={vi.fn()} />);
    expect(screen.getByTestId("ai-label")).toHaveTextContent("AI-generated");
    expect(screen.getByTestId("ai-items")).toHaveTextContent("PROD-PREM-MIN rep Premium too low.");
    expect(screen.getByTestId("client-note")).toHaveTextContent("Dear [CLIENT]");
    expect(screen.getByText(/Sources: PROD-PREM-MIN/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Dismiss" })).toBeDisabled(); // needs a reason
  });

  it("marks rule-based fallback text and shows a recorded decision", () => {
    render(
      <AIOutputView
        out={{ ...base, ai_generated: false, generated_by: "rules_fallback", disposition: "dismissed", disposition_reason: "Not needed", disposed_by_name: "Alex Rivera" }}
        onChanged={vi.fn()}
      />,
    );
    expect(screen.getByTestId("ai-label")).toHaveTextContent("Rule-based");
    expect(screen.getByTestId("disposition")).toHaveTextContent("Dismissed by Alex Rivera: Not needed");
    expect(screen.queryByTestId("dispose")).toBeNull();
  });

  it("shows the documentation review without any verdict", () => {
    render(
      <AIOutputView
        out={{ ...base, task: "documentation_review", output: { quality: "Adequate", summary: "2 checks.", gaps: [{ code: "DOC-AUTOFAIL", description: "x" }], reviewer_questions: ["Q?"], sources: ["DOC-AUTOFAIL"] } }}
        onChanged={vi.fn()}
      />,
    );
    expect(screen.getByTestId("quality")).toHaveTextContent("Adequate");
    expect(screen.getByTestId("ai-gaps")).toHaveTextContent("DOC-AUTOFAIL");
  });
});
