// Role-appropriate navigation: an item is shown only when the user holds one of its actions somewhere.
export interface NavItem {
  to: string;
  label: string;
  anyOf?: string[]; // undefined = every signed-in user
}

export const NAV_ITEMS: NavItem[] = [
  { to: "/admin/annx", label: "Home" },
  { to: "/transactions", label: "Status of Business", anyOf: ["status_of_business.view", "transaction.create"] },
  { to: "/review", label: "Review queue", anyOf: ["review.queue"] },
  { to: "/transmission", label: "Transmission", anyOf: ["platform.operate", "report.run"] },
  { to: "/products", label: "Products", anyOf: ["profile.upload", "profile.activate"] },
  { to: "/shelf", label: "Shelf", anyOf: ["shelf.manage"] },
  { to: "/restrictions", label: "Restrictions", anyOf: ["restriction.manage"] },
  { to: "/suitability", label: "Suitability", anyOf: ["suitability.manage"] },
  { to: "/audit", label: "Audit", anyOf: ["audit.view"] },
  { to: "/organization", label: "Organization", anyOf: ["organization.manage"] },
];

export function visibleNav(can: (action: string) => boolean, items: NavItem[] = NAV_ITEMS): NavItem[] {
  return items.filter((i) => !i.anyOf || i.anyOf.some(can));
}

export function canOpen(path: string, can: (action: string) => boolean): boolean {
  const item = NAV_ITEMS.find((i) => i.to === path);
  return !!item && (!item.anyOf || item.anyOf.some(can));
}
