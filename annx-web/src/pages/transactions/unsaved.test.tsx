import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { TxDetail } from "../../api/types";

vi.mock("../../auth", () => ({ useApi: () => ({}) }));

const { SectionForm } = await import("./WizardSections");

const tx = { id: "t1", data_version: 3, data: { plan: { plan_type: "non_qualified", owner_type: "individual" } },
             product: { riders: [], allocations: [], issue_age: null, premium: null } } as unknown as TxDetail;

describe("SectionForm unsaved changes (PRD gap assessment FR-009)", () => {
  it("reports the edited section while it differs from what is saved, and null once it matches again", async () => {
    const onDraftChange = vi.fn();
    render(<SectionForm tx={tx} section="plan" readOnly={false} busy={false} onSave={vi.fn()}
                        onDraftChange={onDraftChange} />);
    expect(onDraftChange).toHaveBeenLastCalledWith(null); // nothing changed yet

    const planType = screen.getByLabelText("Plan type");
    await userEvent.selectOptions(planType, "roth_ira");
    expect(onDraftChange).toHaveBeenLastCalledWith({ plan_type: "roth_ira", owner_type: "individual" });

    await userEvent.selectOptions(planType, "non_qualified"); // back to the saved value
    expect(onDraftChange).toHaveBeenLastCalledWith(null);
  });
});
