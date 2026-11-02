import { expect, test, type Page } from "@playwright/test";
import { QA_ADMIN_EMAIL } from "../annx.config";

// Unified Ebix LifeAnnx platform (plan U4): the acceptance criteria against the real backend and web app.
const PASSWORD = process.env.ANNX_E2E_PASSWORD ?? "";

async function devKey(page: Page, key: string) {
  await page.goto("/login");
  await page.getByText("Developer sign-in (synthetic users)").click();
  await page.getByLabel("API key").fill(key);
  await page.getByRole("button", { name: "Use developer key" }).click();
}

test("an admin signs in once, opens each business and switches without signing in again", async ({ page }) => {
  // AC-1: the existing sign-in (email and password, server session).
  await page.goto("/login");
  await page.getByLabel("Email address").fill(QA_ADMIN_EMAIL);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign In", exact: true }).click();

  // AC-2: Business Selection shows both businesses.
  await expect(page).toHaveURL(/\/admin\/business-selection$/);
  await expect(page.getByRole("heading", { name: "Select Your Business" })).toBeVisible();
  await expect(page.getByTestId("business-card-life")).toContainText("LifeAnnx – Life Insurance Platform");
  await expect(page.getByTestId("business-card-annuity")).toContainText("Annx – Annuity Business Platform");
  await expect(page.getByTestId("business-counts-life")).toContainText("2 Life cases");
  const token = await page.evaluate(() => sessionStorage.getItem("annx.apiKey"));
  expect(token).toMatch(/^annx_s_/);

  // AC-3: Life Insurance opens the life dashboard and the existing LifeAnnx pages.
  await page.getByTestId("business-card-life").click();
  await expect(page).toHaveURL(/\/admin\/lifeannx$/);
  await expect(page.getByRole("heading", { name: "Life Insurance dashboard" })).toBeVisible();
  await page.getByTestId("life-recent").getByRole("link", { name: "LA-1042" }).click();
  await expect(page).toHaveURL(/\/admin\/lifeannx\/cases\//);
  await expect(page.getByText("Dana Whitfield").first()).toBeVisible();
  // AC-7: an existing LifeAnnx workflow step — the NIGO readiness check — runs in the unified app.
  await page.getByRole("button", { name: "Run readiness check" }).click();
  await expect(page.getByText("No readiness check yet.")).toHaveCount(0);

  // AC-4 and AC-5: Annuity opens the Annx dashboard, same session, no new sign-in.
  await page.getByTestId("switch-annuity").click();
  await expect(page).toHaveURL(/\/admin\/annx$/);
  await expect(page.getByRole("heading", { name: /Welcome, QA Administrator/ })).toBeVisible();
  await expect(page.getByTestId("dashboard")).toBeVisible();
  await page.getByTestId("switch-life").click();
  await expect(page.getByRole("heading", { name: "Life Insurance dashboard" })).toBeVisible();
  await page.getByTestId("switch-overview").click();
  await expect(page.getByTestId("overview-life")).toContainText("Life cases");
  await expect(page.getByTestId("overview-annuity")).toContainText("Annuity applications");
  expect(await page.evaluate(() => sessionStorage.getItem("annx.apiKey"))).toBe(token);
  await expect(page.getByLabel("Email address")).toHaveCount(0); // never back at the sign-in page
});

test("users without a business cannot open it, in the browser or through the API", async ({ page }) => {
  // AC-6, life only: the annuity pages and APIs are refused.
  await devKey(page, "lax_dev_summit_cm");
  await expect(page).toHaveURL(/\/admin\/lifeannx$/);
  await page.goto("/transactions");
  await expect(page.getByTestId("business-denied")).toContainText("No access to Annuity");
  const annuity = await page.request.get("/api/annx/v1/transactions", {
    headers: { Authorization: "Bearer lax_dev_summit_cm" },
  });
  expect(annuity.status()).toBe(403);

  // AC-6, annuity only: the life pages and APIs are refused.
  await page.evaluate(() => sessionStorage.clear());
  await devKey(page, "annx_dev_rep");
  await expect(page).toHaveURL(/\/admin\/annx$/);
  await page.goto("/admin/lifeannx");
  await expect(page.getByTestId("business-denied")).toContainText("No access to Life Insurance");
  const life = await page.request.get("/api/v1/cases", { headers: { Authorization: "Bearer annx_dev_rep" } });
  expect(life.status()).toBe(403);

  // Signed out: everything goes to the sign-in page.
  await page.evaluate(() => sessionStorage.clear());
  await page.goto("/admin/business-selection");
  await expect(page).toHaveURL(/\/login$/);
});
