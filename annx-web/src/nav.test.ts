import { describe, expect, it } from "vitest";
import { NAV_ITEMS, canOpen, visibleNav } from "./nav";

const holding = (...actions: string[]) => (a: string) => actions.includes(a);

describe("visibleNav", () => {
  it("shows Organization only to users who can administer it", () => {
    expect(visibleNav(holding("transaction.create")).map((i) => i.label)).toEqual(["Home", "Status of Business"]);
    expect(visibleNav(holding("organization.manage")).map((i) => i.label)).toEqual(["Home", "Organization"]);
  });

  it("shows Products to carrier users who can upload or activate profiles", () => {
    expect(visibleNav(holding("profile.upload")).map((i) => i.label)).toContain("Products");
    expect(visibleNav(holding("profile.activate")).map((i) => i.label)).toContain("Products");
    expect(visibleNav(holding("forms.manage")).map((i) => i.label)).not.toContain("Products");
  });

  it("always includes items without required actions", () => {
    expect(visibleNav(() => false)).toEqual(NAV_ITEMS.filter((i) => !i.anyOf));
  });

  it("guards routes the same way", () => {
    expect(canOpen("/products", holding("profile.activate"))).toBe(true);
    expect(canOpen("/products", holding("transaction.create"))).toBe(false);
    expect(canOpen("/nope", () => true)).toBe(false);
  });
});
