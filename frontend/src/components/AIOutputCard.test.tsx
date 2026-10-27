import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { AIJob } from "../api/types";
import { AIOutputCard } from "./AIOutputCard";

function job(overrides: Partial<AIJob> = {}): AIJob {
  return {
    id: "job-1",
    task: "nigo_explain",
    subject_type: "rule_run",
    subject_id: "run-1",
    case_id: "case-1",
    status: "succeeded",
    provider: "anthropic",
    model: "claude-opus-5-5",
    template_version: "nigo_explain.v1",
    attempts: 1,
    latency_ms: 812,
    input_fields: ["findings"],
    result: {
      generated_by: "ai",
      ai_generated: true,
      label: "AI-generated draft. Assistive only: a person must accept or dismiss it. It decides nothing.",
      sources: ["SIG-AGENT"],
      summary: "One blocker is open.",
      findings: [{ rule_code: "SIG-AGENT", explanation: "The agent has not signed.", suggested_fix: "Get it signed." }],
    },
    errors: [],
    requested_by: "u1",
    created_at: "2026-10-26T10:00:00Z",
    finished_at: "2026-10-26T10:00:01Z",
    disposition: null,
    disposition_reason: null,
    disposed_by: null,
    disposed_at: null,
    ...overrides,
  };
}

const noop = async () => {};

describe("AIOutputCard", () => {
  it("labels AI content and shows its sources and model", () => {
    render(<AIOutputCard job={job()} onAccept={noop} onDismiss={noop} />);
    expect(screen.getByTestId("ai-label")).toHaveTextContent("AI-generated");
    expect(screen.getByText(/Assistive only/)).toBeInTheDocument();
    expect(screen.getAllByText("SIG-AGENT").length).toBeGreaterThan(0);
    expect(screen.getByText(/claude-opus-5-5 · nigo_explain.v1 · 1 attempt/)).toBeInTheDocument();
  });

  it("labels rule-based fallback output differently", () => {
    const fallback = job({
      status: "fallback",
      result: { ...job().result!, generated_by: "rules_fallback", ai_generated: false, label: "Rule-based text" },
    });
    render(<AIOutputCard job={fallback} onAccept={noop} onDismiss={noop} />);
    expect(screen.getByTestId("ai-label")).toHaveTextContent("Rule-based fallback");
  });

  it("accepts with one click", async () => {
    const onAccept = vi.fn(noop);
    render(<AIOutputCard job={job()} onAccept={onAccept} onDismiss={noop} />);
    await userEvent.click(screen.getByRole("button", { name: "Accept" }));
    expect(onAccept).toHaveBeenCalledWith(expect.objectContaining({ id: "job-1" }));
  });

  it("requires a reason before it can be dismissed", async () => {
    const onDismiss = vi.fn(noop);
    render(<AIOutputCard job={job()} onAccept={noop} onDismiss={onDismiss} />);
    await userEvent.click(screen.getByRole("button", { name: "Dismiss…" }));
    const confirm = screen.getByRole("button", { name: "Confirm dismiss" });
    expect(confirm).toBeDisabled();

    const box = screen.getByLabelText(/Why are you dismissing/);
    await userEvent.type(box, "  no ");
    expect(confirm).toBeDisabled(); // whitespace does not count
    await userEvent.click(confirm);
    expect(onDismiss).not.toHaveBeenCalled();

    await userEvent.type(box, "t relevant to this carrier");
    expect(confirm).toBeEnabled();
    await userEvent.click(confirm);
    expect(onDismiss).toHaveBeenCalledWith(expect.objectContaining({ id: "job-1" }), "no t relevant to this carrier");
  });

  it("shows the disposition and hides the buttons once decided", () => {
    render(
      <AIOutputCard
        job={job({ disposition: "dismissed", disposition_reason: "Wrong tone" })}
        onAccept={noop}
        onDismiss={noop}
      />,
    );
    expect(screen.getByTestId("ai-disposition")).toHaveTextContent("dismissed");
    expect(screen.getByText("Wrong tone")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Accept" })).not.toBeInTheDocument();
  });

  it("hides accept and dismiss for users without permission", () => {
    render(<AIOutputCard job={job()} onAccept={noop} onDismiss={noop} canDispose={false} />);
    expect(screen.queryByRole("button", { name: "Accept" })).not.toBeInTheDocument();
  });

  it("renders a best-interest quality review without any verdict wording of its own", () => {
    const bi = job({
      task: "bi_quality_review",
      result: {
        generated_by: "ai",
        ai_generated: true,
        label: "AI-generated draft.",
        sources: ["BI-RATIONALE"],
        quality: "Weak",
        summary: "3 checks open.",
        gaps: [{ check_code: "BI-RATIONALE", description: "Rationale has 6 words." }],
        reviewer_questions: ["Why this surrender period?"],
      },
    });
    render(<AIOutputCard job={bi} onAccept={noop} onDismiss={noop} />);
    expect(screen.getByText("Weak")).toBeInTheDocument();
    expect(screen.getByText("Why this surrender period?")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/suitable|approved/i);
  });
});
