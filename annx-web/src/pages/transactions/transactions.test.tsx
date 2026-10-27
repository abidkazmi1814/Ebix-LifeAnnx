import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { TxDetail } from "../../api/types";
import { DEFAULT_COLUMNS, nextSort, normaliseColumns } from "./common";
import { SectionForm, clean } from "./WizardSections";

describe("Status of Business columns (LA-SOB-03)", () => {
  it("defaults, keeps the canonical order and always includes owner and status", () => {
    expect(normaliseColumns(null)).toEqual(DEFAULT_COLUMNS);
    expect(normaliseColumns(["premium", "unknown", "product"])).toEqual(["owner", "product", "premium", "status"]);
  });

  it("sorts by a new column descending and flips the same column", () => {
    expect(nextSort({ sort: "updated", order: "desc" }, "owner")).toEqual({ sort: "owner", order: "desc" });
    expect(nextSort({ sort: "owner", order: "desc" }, "owner")).toEqual({ sort: "owner", order: "asc" });
  });
});

describe("clean", () => {
  it("drops cleared fields so they are saved as not entered", () => {
    expect(clean({ owner: { first_name: "Ana", last_name: "", dob: undefined }, list: [{ a: "" }] })).toEqual({
      owner: { first_name: "Ana" },
      list: [{}],
    });
  });
});

const tx = {
  id: "t1",
  status: "pending",
  data: { plan: { plan_type: "roth_ira" } },
  product: { riders: [], allocations: [], issue_age: null, premium: null },
  carrier_product_code: "EAC-FIA-7",
} as unknown as TxDetail;

describe("SectionForm", () => {
  it("saves the section draft and moves on", () => {
    const onSave = vi.fn();
    render(<SectionForm tx={tx} section="plan" readOnly={false} busy={false} onSave={onSave} />);
    fireEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    expect(onSave).toHaveBeenCalledWith({ plan_type: "roth_ira" }, true);
  });

  it("is read-only without the edit action (AC-SOB-02)", () => {
    render(<SectionForm tx={tx} section="plan" readOnly busy={false} onSave={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Save and continue" })).toBeNull();
    expect(screen.getAllByRole("combobox")[0]).toBeDisabled();
  });
});
