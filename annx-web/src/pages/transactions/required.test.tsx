import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { Completeness, TxDetail } from "../../api/types";

const api = { validationState: vi.fn(), validate: vi.fn() };
vi.mock("../../auth", () => ({ useApi: () => api }));

const { SectionForm } = await import("./WizardSections");
const { ValidationPanel } = await import("./ValidationPanel");

const tx = (data: Record<string, unknown> = {}) =>
  ({ id: "t1", data_version: 3, data, actions: ["edit", "validate"], status: "pending",
     product: { riders: [], allocations: [], issue_age: null, premium: null } }) as unknown as TxDetail;

const missingTaxId = { code: "APP-REQ-PARTIES-OWNER-TAX_ID_LAST4", source: "application", field: "parties.owner.tax_id_last4",
                       section: "parties", message: "Owner tax ID (last 4) is required" } as const;

describe("required entries in the wizard (user decision 2026-10-28)", () => {
  it("marks required fields, shows the message under the field and lists what the step still needs", () => {
    render(
      <SectionForm tx={tx()} section="parties" readOnly={false} busy={false} onSave={vi.fn()}
                   status={{ required: new Set(["parties.owner.tax_id_last4", "parties.owner.state"]),
                             messages: { "parties.owner.tax_id_last4": [missingTaxId.message] } }}
                   needs={[missingTaxId]} />,
    );
    const taxId = screen.getByText("Tax ID (last 4 digits only)").closest("label")!;
    expect(within(taxId).getByTitle("Required")).toBeInTheDocument();
    expect(within(taxId).getByRole("alert")).toHaveTextContent("Owner tax ID (last 4) is required");
    expect(within(screen.getByText("Residence state").closest("label")!).getByTitle("Required")).toBeInTheDocument();
    expect(within(screen.getByText("Email").closest("label")!).queryByTitle("Required")).toBeNull(); // optional
    expect(screen.getByTestId("section-needs")).toHaveTextContent("Owner tax ID (last 4) is required");
  });

  it("asks for the joint owner when the plan's owner type is joint", () => {
    // As saved by the server: people not entered yet are null.
    const saved = { plan: { owner_type: "joint" },
                    parties: { owner: null, joint_owner: null, annuitant: null, annuitant_same_as_owner: false } };
    render(<SectionForm tx={tx(saved)} section="parties" readOnly={false} busy={false} onSave={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Joint owner" })).toBeInTheDocument();
    expect(screen.getByText("Joint owner first name")).toBeInTheDocument();
  });

  it("keeps Validate off until nothing required is missing, and links each item to its step", async () => {
    api.validationState.mockResolvedValue({ can_submit: false, submit_blocked_because: null, documents: [], latest: null });
    const onGoTo = vi.fn();
    const incomplete: Completeness = { complete: false, required: [], missing: [missingTaxId], invalid: [] };
    const { rerender } = render(
      <ValidationPanel tx={tx()} onGoTo={onGoTo} onValidated={vi.fn()} onSubmitted={vi.fn()}
                       completeness={incomplete} sectionLabel={() => "Parties"} />,
    );
    expect(screen.getByRole("button", { name: "Validate" })).toBeDisabled();
    const blocked = screen.getByTestId("validate-blocked");
    expect(blocked).toHaveTextContent("Complete the required information first (1)");
    await userEvent.click(within(blocked).getByRole("button", { name: "Parties" }));
    expect(onGoTo).toHaveBeenCalledWith("parties");

    rerender(
      <ValidationPanel tx={tx()} onGoTo={onGoTo} onValidated={vi.fn()} onSubmitted={vi.fn()}
                       completeness={{ complete: true, required: [], missing: [], invalid: [] }} />,
    );
    expect(screen.getByRole("button", { name: "Validate" })).toBeEnabled();
    expect(screen.queryByTestId("validate-blocked")).not.toBeInTheDocument();
  });
});
