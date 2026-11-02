import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import type { BusinessId } from "../api/types";
import { businessOfPath, landingPath } from "./businesses";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const LABELS = { life: "Life Insurance — LifeAnnx", annuity: "Annuity — Annx" };
const TOKEN = "annx_s_platform";

const LIFE_COUNTS = { cases: 2, by_status: { draft: 2 }, open_requirements: 2, overdue_requirements: 2,
                      cases_with_overdue: 2, open_tasks: 0, legacy_annuity_cases: 1 };
const LA_1042 = { id: "c1", case_number: "LA-1042", client_name: "Dana Whitfield", product_name: "Level Term 20",
                  product_type: "term_life", carrier_name: "Example Mutual", status: "draft", advisor_name: "Alex Rivera",
                  open_requirements: 1, overdue_requirements: 1, updated_at: "2026-10-27T10:00:00Z" };
const LIFE_DASHBOARD = { scope: "all", counts: LIFE_COUNTS, recent: [LA_1042], attention: [LA_1042],
                         legacy_annuity: [{ id: "c9", case_number: "AN-2088", product_type: "fia",
                                            product_name: "Horizon Index 10 FIA", status: "submitted" }] };
const ANNUITY_OVERVIEW = { available: true, transactions: 7, by_status: { pending: 5, under_review: 1, transmitted: 1 },
                           review_queue: 1, recent_rejects: 1 };

/** A signed-in user with the given businesses; answers the platform, Annx and LifeAnnx APIs the shell calls. */
function signedIn(businesses: BusinessId[], path = "/") {
  sessionStorage.setItem("annx.apiKey", TOKEN);
  window.history.pushState({}, "", path);
  const fn = vi.fn(async (url: string, _init?: RequestInit) => {
    const u = String(url);
    if (u.endsWith("/api/annx/v1/platform/me")) {
      return json({
        user_id: "u1", name: "Abid Kazmi", email: "abid.kazmi@ebix.com", tenant_name: "Summit Ridge Securities",
        lifeannx_role: "admin", annx_partner_code: "SRS01", businesses: businesses.map((id) => ({ id, label: LABELS[id] })),
      });
    }
    if (u.endsWith("/api/annx/v1/me")) {
      return json({
        tenant_id: "t1", partner_name: "Summit Ridge Securities", partner_type: "distributor", partner_code: "SRS01",
        user_id: "u1", name: "Abid Kazmi", persona: "Firm administrator", home_unit_id: null, home_unit_name: null,
        actions: ["transaction.create"], grants: [],
      });
    }
    if (u.endsWith("/api/v1/me")) {
      return json({ tenant_id: "t1", tenant_name: "Summit Ridge Securities", user_id: "u1", name: "Abid Kazmi",
                    role: "admin", permissions: ["audit:read"] });
    }
    if (u.includes("/api/v1/cases/")) return json({ error: { code: "not_found", message: "case not found" } }, 404);
    if (u.endsWith("/api/v1/cases")) return json([]);
    if (u.endsWith("/api/annx/v1/dashboard")) return json({ recent_rejects: [], unread_notifications: 0 });
    if (u.endsWith("/api/annx/v1/platform/life-dashboard")) return json(LIFE_DASHBOARD);
    if (u.endsWith("/api/annx/v1/platform/overview")) {
      return json({
        life: businesses.includes("life") ? { available: true, ...LIFE_COUNTS } : null,
        annuity: businesses.includes("annuity") ? ANNUITY_OVERVIEW : null,
      });
    }
    if (u.endsWith("/healthz")) return json({ status: "ok", app: "annx", env: "test", database: "x", schema_revision: "0013" });
    return json([]);
  });
  vi.stubGlobal("fetch", fn);
  render(<App />);
  return fn;
}

const called = (fn: ReturnType<typeof vi.fn>, suffix: string) => fn.mock.calls.some(([u]) => String(u).endsWith(suffix));

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
  window.history.pushState({}, "", "/");
});

describe("business selection (unified platform)", () => {
  it("sends a user with both businesses to Select Your Business, with both cards", async () => {
    signedIn(["life", "annuity"]);
    expect(await screen.findByRole("heading", { name: "Select Your Business" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Welcome to Ebix LifeAnnx" })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/admin/business-selection");
    expect(screen.getByTestId("business-card-life")).toHaveAttribute("href", "/admin/lifeannx");
    expect(screen.getByTestId("business-card-life")).toHaveTextContent("LifeAnnx – Life Insurance Platform");
    expect(screen.getByTestId("business-card-annuity")).toHaveAttribute("href", "/admin/annx");
    expect(screen.getByTestId("business-card-annuity")).toHaveTextContent("Annx – Annuity Business Platform");
  });

  it("opens each business from its card and switches between them without signing in again", async () => {
    const fetchMock = signedIn(["life", "annuity"]);
    await userEvent.click(await screen.findByTestId("business-card-life"));
    expect(await screen.findByRole("heading", { name: "Life Insurance dashboard" })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/admin/lifeannx");
    expect(screen.getByRole("link", { name: "Audit" })).toHaveAttribute("href", "/admin/lifeannx/audit");
    await userEvent.click(screen.getByRole("link", { name: "Cases" }));
    expect(await screen.findByRole("heading", { name: "Cases" })).toBeInTheDocument();
    // The LifeAnnx pages use the same platform session.
    const lifeMe = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/api/v1/me"));
    expect((lifeMe?.[1]?.headers as Record<string, string>).Authorization).toBe(`Bearer ${TOKEN}`);
    expect(sessionStorage.getItem("lifeannx.apiKey")).toBe(TOKEN);

    await userEvent.click(screen.getByTestId("switch-annuity"));
    expect(await screen.findByRole("heading", { name: /Welcome, Abid Kazmi/ })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/admin/annx");
    expect(screen.getByRole("link", { name: "Status of Business" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([u]) => String(u).endsWith("/auth/login"))).toHaveLength(0);
  });

  it("takes a life-only user straight to Life Insurance and blocks the annuity pages", async () => {
    const fetchMock = signedIn(["life"]);
    expect(await screen.findByRole("heading", { name: "Life Insurance dashboard" })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/admin/lifeannx");
    expect(screen.queryByTestId("switch-annuity")).not.toBeInTheDocument();
    expect(called(fetchMock, "/api/annx/v1/me")).toBe(false); // no Annx profile is asked for
    window.history.pushState({}, "", "/transactions");
    window.dispatchEvent(new PopStateEvent("popstate"));
    expect(await screen.findByTestId("business-denied")).toHaveTextContent("No access to Annuity");
  });

  it("blocks the life pages for an annuity-only user and never calls the life API", async () => {
    const fetchMock = signedIn(["annuity"], "/admin/lifeannx/cases");
    expect(await screen.findByTestId("business-denied")).toHaveTextContent("No access to Life Insurance");
    expect(fetchMock.mock.calls.some(([u]) => String(u).startsWith("/api/v1/"))).toBe(false);
    expect(screen.queryByTestId("business-card-life")).not.toBeInTheDocument();
  });

  it("opens the hosted LifeAnnx links (/cases/…) inside the life business", async () => {
    signedIn(["life", "annuity"], "/cases/c-123");
    await waitFor(() => expect(window.location.pathname).toBe("/admin/lifeannx/cases/c-123"));
  });

  it("signing out forgets the session for both businesses", async () => {
    signedIn(["life", "annuity"], "/admin/lifeannx");
    await screen.findByRole("heading", { name: "Life Insurance dashboard" });
    await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(sessionStorage.getItem("annx.apiKey")).toBeNull());
    expect(sessionStorage.getItem("lifeannx.apiKey")).toBeNull();
  });
});

describe("session end on the hosted LifeAnnx pages (PRD gap assessment EC-01)", () => {
  it("a 401 from the life API ends the platform session and returns to sign-in", async () => {
    const fetchMock = signedIn(["life"], "/admin/lifeannx/cases");
    expect(await screen.findByRole("heading", { name: "Cases" })).toBeInTheDocument();
    // The session ends on the server (idle timeout or sign-out elsewhere): the life API now answers 401.
    fetchMock.mockImplementation(async (url: string) =>
      String(url).includes("/api/v1/")
        ? json({ error: { code: "unauthenticated", message: "session ended" } }, 401)
        : json({ password: true, sso: false, sso_provider_name: "SSO", idle_minutes: 20, developer_keys: true }),
    );
    await userEvent.click(screen.getByRole("link", { name: "Best-interest reviews" }));
    await waitFor(() => expect(window.location.pathname).toBe("/login"));
    expect(sessionStorage.getItem("annx.apiKey")).toBeNull();
    expect(sessionStorage.getItem("lifeannx.apiKey")).toBeNull();
  });
});

describe("dashboards and Executive Overview (plan U3)", () => {
  it("shows real counts and Open … Dashboard on the selection cards, plus the Executive Overview", async () => {
    signedIn(["life", "annuity"]);
    expect(await screen.findByTestId("business-counts-life")).toHaveTextContent("2 Life cases");
    expect(screen.getByTestId("business-counts-annuity")).toHaveTextContent("7 Annuity applications");
    expect(screen.getByTestId("business-card-life")).toHaveTextContent("Open Life Insurance Dashboard");
    expect(screen.getByTestId("business-card-overview")).toHaveAttribute("href", "/admin/executive-overview");
  });

  it("the Life dashboard counts life cases only and labels LifeAnnx annuity cases as legacy", async () => {
    signedIn(["life", "annuity"], "/admin/lifeannx");
    const tiles = await screen.findByTestId("life-tiles");
    expect(tiles).toHaveTextContent("2Life cases");
    expect(tiles).toHaveTextContent("2Overdue requirements");
    expect(screen.getByTestId("life-attention")).toHaveTextContent("LA-1042");
    expect(within(screen.getByTestId("life-attention")).getByRole("link", { name: "LA-1042" })).toHaveAttribute(
      "href",
      "/admin/lifeannx/cases/c1",
    );
    const legacy = screen.getByTestId("life-legacy");
    expect(legacy).toHaveTextContent("legacy");
    expect(legacy).toHaveTextContent("AN-2088");
    expect(screen.getByTestId("life-recent")).not.toHaveTextContent("AN-2088");
  });

  it("the Executive Overview shows a section per business with counts only", async () => {
    signedIn(["life", "annuity"], "/admin/executive-overview");
    expect(await screen.findByRole("heading", { name: "Executive Overview" })).toBeInTheDocument();
    expect(await screen.findByTestId("overview-life-tiles")).toHaveTextContent("1Legacy annuity cases");
    expect(screen.getByTestId("overview-annuity-tiles")).toHaveTextContent("1Waiting for review");
    expect(screen.getByTestId("overview-annuity")).toHaveTextContent("pending 5");
    expect(screen.queryByRole("table")).not.toBeInTheDocument(); // counts, no record lists
  });

  it("a one-business user sees only that business in the overview", async () => {
    signedIn(["annuity"], "/admin/executive-overview");
    expect(await screen.findByTestId("overview-annuity")).toBeInTheDocument();
    expect(screen.queryByTestId("overview-life")).not.toBeInTheDocument();
  });
});

describe("landing and business of a page", () => {
  it("lands on selection, the only business, or no access", () => {
    expect(landingPath(["life", "annuity"])).toBe("/admin/business-selection");
    expect(landingPath(["annuity"])).toBe("/admin/annx");
    expect(landingPath(["life"])).toBe("/admin/lifeannx");
    expect(landingPath([])).toBe("/admin/no-access");
  });

  it("knows which business a page belongs to", () => {
    expect(businessOfPath("/admin/lifeannx/cases/1")).toBe("life");
    expect(businessOfPath("/admin/lifeannxyz")).toBe("annuity");
    expect(businessOfPath("/transactions/9")).toBe("annuity");
    expect(businessOfPath("/admin/business-selection")).toBeNull();
  });
});
