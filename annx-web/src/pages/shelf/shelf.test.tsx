import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { query } from "../../api/client";
import type { EffectiveView, Restriction, Selection } from "../../api/types";
import { visibleNav } from "../../nav";
import { EffectiveRules, defaultValues } from "../restrictions/RestrictionsPage";
import { SelectionResult } from "./ShelfPage";
import { US_STATES, describeValues } from "./common";

describe("navigation", () => {
  it("shows Shelf to product administrators and Restrictions to compliance administrators", () => {
    const labels = (actions: string[]) => visibleNav((a) => actions.includes(a)).map((i) => i.label);
    expect(labels(["shelf.manage"])).toEqual(["Home", "Shelf"]);
    expect(labels(["restriction.manage"])).toEqual(["Home", "Restrictions"]);
    expect(labels(["transaction.create"])).toEqual(["Home", "Status of Business"]);
  });
});

describe("describeValues", () => {
  it("summarises each restriction type in one line", () => {
    expect(describeValues("ages", { party: "owner", max: 75 })).toBe("owner age ≤ 75");
    expect(describeValues("ages", { party: "annuitant", min: 18, max: 90 })).toBe("annuitant age 18–90");
    expect(describeValues("plan", { allowed: ["non_qualified", "roth_ira"] })).toBe("allowed: non qualified, roth ira");
    expect(describeValues("availability", { transaction_types: ["new_business"], states: ["MT"] })).toBe(
      "blocks new business in MT",
    );
    expect(describeValues("availability", { transaction_types: ["subsequent_premium"], states: US_STATES })).toBe(
      "blocks subsequent premium in all states",
    );
    expect(describeValues("riders", { excluded: ["GMWB"] })).toBe("excluded: GMWB");
    expect(describeValues("e_signature", { allowed: false })).toBe("e-signature not allowed");
  });

  it("starts each type with values the backend accepts in shape", () => {
    expect(defaultValues("availability")).toEqual({ transaction_types: ["new_business"], states: [] });
    expect(defaultValues("plan")).toEqual({ allowed: [] });
    expect(defaultValues("programs")).toEqual({ excluded: [] });
  });
});

describe("query", () => {
  it("leaves out empty parameters", () => {
    expect(query({ environment: "test", carrier: undefined, product: "" })).toBe("environment=test");
  });
});

const selection: Selection = {
  environment: "test",
  state: "NY",
  transaction_type: "new_business",
  business_unit_id: "u1",
  business_unit_name: "Boston Branch",
  on: "2026-10-27",
  products: [
    {
      carrier_code: "EAC01",
      carrier_name: "Evergreen",
      carrier_product_code: "EAC-MYGA-5",
      version: "2026.1",
      name: "Steady Rate 5",
      product_type: "myga",
      offered: true,
      reasons: [],
    },
    {
      carrier_code: "EAC01",
      carrier_name: "Evergreen",
      carrier_product_code: "EAC-FIA-7",
      version: "2026.1",
      name: "Horizon Index 7",
      product_type: "fia",
      offered: false,
      reasons: ["the carrier does not offer it in NY"],
    },
  ],
};

describe("SelectionResult (US-04)", () => {
  it("lists offered products and gives the reason for each product not offered", () => {
    render(<SelectionResult selection={selection} />);
    expect(screen.getAllByTestId("offered")).toHaveLength(1);
    const withheld = screen.getAllByTestId("withheld");
    expect(withheld).toHaveLength(1);
    expect(within(withheld[0]).getByText("the carrier does not offer it in NY")).toBeInTheDocument();
    expect(screen.getByText(/Offered to Boston Branch · NY · new business \(1\)/)).toBeInTheDocument();
  });
});

const source = (level: string, name: string, max: number): Restriction => ({
  id: `${level}-${max}`,
  series_id: level,
  version: 1,
  name,
  level,
  restriction_type: "ages",
  target_carrier_code: level === "cross_product" ? null : "EAC01",
  target_product_code: level === "product" ? "EAC-FIA-10" : null,
  values: { party: "owner", max },
  effective_date: "2026-10-27",
  ended: false,
  note: "",
  created_by: null,
  created_by_name: "Casey Nguyen",
  created_at: "2026-10-27T10:00:00Z",
});

describe("EffectiveRules (US-14)", () => {
  it("shows the combined value with each inherited level", () => {
    const view: EffectiveView = {
      carrier_code: "EAC01",
      carrier_product_code: "EAC-FIA-10",
      on: "2026-10-27",
      rules: [
        {
          restriction_type: "ages",
          party: "owner",
          value: { party: "owner", max: 75 },
          conflict: null,
          sources: [source("cross_product", "Firm maximum owner age", 85), source("product", "Horizon Index 10", 75)],
        },
        {
          restriction_type: "plan",
          party: null,
          value: { allowed: [] },
          conflict: "the levels together allow nothing",
          sources: [],
        },
      ],
    };
    render(<EffectiveRules view={view} />);
    const [ages, plan] = screen.getAllByTestId("effective-rule");
    expect(ages).toHaveTextContent("owner age ≤ 75");
    expect(ages).toHaveTextContent("cross product Firm maximum owner age: owner age ≤ 85");
    expect(ages).toHaveTextContent("product Horizon Index 10: owner age ≤ 75");
    expect(plan).toHaveTextContent("the levels together allow nothing");
  });
});
