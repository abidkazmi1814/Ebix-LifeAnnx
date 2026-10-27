import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ActionInfo } from "../../api/types";
import { RoleEditor } from "./RoleEditor";

const ACTIONS: ActionInfo[] = [
  { code: "transaction.create", spec_id: "ACT-02", label: "Create transaction", area: "Transactions", allowed: true },
  { code: "transaction.edit", spec_id: "ACT-03", label: "Edit transaction", area: "Transactions", allowed: true },
  { code: "profile.upload", spec_id: "ACT-11", label: "Upload profile message", area: "Products", allowed: false },
  { code: "report.run", spec_id: "ACT-22", label: "Run reports", area: "Administration", allowed: true },
];

describe("RoleEditor", () => {
  it("groups actions by area and disables those not available to the partner type", () => {
    render(<RoleEditor actions={ACTIONS} onSave={() => {}} />);
    expect(screen.getByText("Transactions").tagName).toBe("LEGEND");
    expect(screen.getByRole("checkbox", { name: /Upload profile message/ })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: /Create transaction/ })).toBeEnabled();
  });

  it("needs a name and at least one action, then saves the sorted action codes", async () => {
    const onSave = vi.fn();
    render(<RoleEditor actions={ACTIONS} onSave={onSave} />);
    const save = screen.getByRole("button", { name: "Save role" });
    expect(save).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Role name"), "Sales assistant");
    expect(save).toBeDisabled(); // no actions yet
    await userEvent.click(screen.getByRole("checkbox", { name: /Run reports/ }));
    await userEvent.click(screen.getByRole("checkbox", { name: /Create transaction/ }));
    await userEvent.click(save);
    expect(onSave).toHaveBeenCalledWith({
      name: "Sales assistant",
      description: "",
      actions: ["report.run", "transaction.create"],
    });
  });

  it("edits an existing role without renaming it", async () => {
    const onSave = vi.fn();
    render(
      <RoleEditor
        actions={ACTIONS}
        initial={{ name: "Reviewer", description: "Reviews", actions: ["report.run"] }}
        nameEditable={false}
        onSave={onSave}
      />,
    );
    expect(screen.getByLabelText("Role name")).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: /Run reports/ })).toBeChecked();
    await userEvent.click(screen.getByRole("checkbox", { name: /Run reports/ }));
    expect(screen.getByRole("button", { name: "Save role" })).toBeDisabled();
  });
});
