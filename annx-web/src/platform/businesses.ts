// The two businesses of the unified Ebix LifeAnnx platform and where each one lives in the web app (plan U2).
// Access is decided by the server (GET /platform/me lists the user's businesses, and every API of a business refuses
// users without it); these helpers only choose what to show.
import type { BusinessId } from "../api/types";

export interface BusinessInfo {
  id: BusinessId;
  name: string; // the business
  product: string; // the application that runs it
  title: string; // what the product is, shown after its name on the selection page
  home: string;
  summary: string;
}

export const SELECTION_PATH = "/admin/business-selection";
export const NO_ACCESS_PATH = "/admin/no-access";
export const OVERVIEW_PATH = "/admin/executive-overview";
export const LIFE_HOME = "/admin/lifeannx";
export const ANNUITY_HOME = "/admin/annx";

export const BUSINESSES: Record<BusinessId, BusinessInfo> = {
  life: {
    id: "life",
    name: "Life Insurance",
    product: "LifeAnnx",
    title: "Life Insurance Platform",
    home: LIFE_HOME,
    summary: "Life new-business cases: requirements, NIGO readiness checks, best-interest reviews and AI explanations.",
  },
  annuity: {
    id: "annuity",
    name: "Annuity",
    product: "Annx",
    title: "Annuity Business Platform",
    home: ANNUITY_HOME,
    summary: "Annuity products and shelf, suitability, applications, review, transmission and audit.",
  },
};

export const BUSINESS_ORDER: BusinessId[] = ["life", "annuity"];

/** Where a user goes after signing in: the selection page with two or more businesses, else their only one. */
export function landingPath(businesses: BusinessId[]): string {
  if (businesses.length > 1) return SELECTION_PATH;
  if (businesses.length === 1) return BUSINESSES[businesses[0]].home;
  return NO_ACCESS_PATH;
}

/** Which business a page belongs to; null for platform pages (selection, no access). */
export function businessOfPath(pathname: string): BusinessId | null {
  if ([SELECTION_PATH, NO_ACCESS_PATH, OVERVIEW_PATH, "/"].includes(pathname)) return null;
  if (pathname === LIFE_HOME || pathname.startsWith(`${LIFE_HOME}/`)) return "life";
  return "annuity"; // every other signed-in page is an Annx page
}

// Navigation of the hosted LifeAnnx pages: the same items and permissions as LifeAnnx's own header.
export interface LifeNavItem {
  to: string;
  label: string;
  permission?: string;
}

export const LIFE_NAV: LifeNavItem[] = [
  { to: LIFE_HOME, label: "Dashboard" },
  { to: `${LIFE_HOME}/cases`, label: "Cases" },
  { to: `${LIFE_HOME}/new`, label: "New case", permission: "case:edit" },
  { to: `${LIFE_HOME}/reviews`, label: "Best-interest reviews" },
  { to: `${LIFE_HOME}/rule-sets`, label: "Rules", permission: "ruleset:view" },
  { to: `${LIFE_HOME}/audit`, label: "Audit", permission: "audit:read" },
  { to: `${LIFE_HOME}/integrations`, label: "Integrations", permission: "integration:write" },
  { to: `${LIFE_HOME}/products`, label: "Products", permission: "ruleset:manage" },
];
