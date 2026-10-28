import { expect, test, type Page } from "@playwright/test";
import { QA_ADMIN_EMAIL } from "../annx.config";

// PRD gap assessment, Phase 1, against the real backend: the wizard's unsaved-changes prompt, submission attempts with
// a support reference, and the hosted LifeAnnx pages returning to sign-in when the session ends.
const PASSWORD = process.env.ANNX_E2E_PASSWORD ?? "";
const REP = { Authorization: "Bearer annx_dev_rep" };

async function devKey(page: Page, key: string) {
  await page.goto("/login");
  await page.getByText("Developer sign-in (synthetic users)").click();
  await page.getByLabel("API key").fill(key);
  await page.getByRole("button", { name: "Use developer key" }).click();
}

async function openMaria(page: Page): Promise<string> {
  const rows = await (await page.request.get("/api/annx/v1/transactions?q=Delgado", { headers: REP })).json();
  const id = rows.find((r: { owner_name: string }) => r.owner_name === "Maria Delgado").id;
  await page.goto(`/transactions/${id}`);
  await expect(page.getByTestId("wizard-section")).toBeVisible();
  return id;
}

async function step(page: Page, label: string) {
  await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: label }).click();
}

test("the wizard asks before unsaved changes are lost", async ({ page }) => {
  await devKey(page, "annx_dev_rep");
  await openMaria(page);
  await step(page, "Plan");
  const planType = page.getByLabel("Plan type");
  const saved = await planType.inputValue();
  const other = saved === "roth_ira" ? "traditional_ira" : "roth_ira";

  await planType.selectOption(other);
  await step(page, "Parties");
  const guard = page.getByTestId("unsaved-guard");
  await expect(guard).toContainText("You have unsaved changes in Plan");
  await guard.getByRole("button", { name: "Stay here" }).click();
  await expect(guard).toHaveCount(0);
  await expect(planType).toHaveValue(other); // still there

  await step(page, "Parties");
  await guard.getByRole("button", { name: "Discard changes" }).click();
  await expect(page.getByTestId("wizard-section")).toContainText("Parties");
  await step(page, "Plan");
  await expect(page.getByLabel("Plan type")).toHaveValue(saved); // nothing was saved

  const version = page.getByTestId("data-version");
  const before = await version.innerText();
  await page.getByLabel("Plan type").selectOption(other);
  await step(page, "Parties");
  await guard.getByRole("button", { name: "Save and go" }).click();
  await expect(page.getByTestId("wizard-section")).toContainText("Parties");
  await expect(version).not.toHaveText(before);
  await expect(page.getByTestId("updated-by")).toHaveText("Alex Rivera");
  await step(page, "Plan");
  await expect(page.getByLabel("Plan type")).toHaveValue(other); // stored

  // Put Maria back as seeded, so the other journeys see the same data.
  await page.getByLabel("Plan type").selectOption(saved);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByTestId("unsaved-guard")).toHaveCount(0);
});

test("submission and transmission attempts show with a support reference", async ({ page }) => {
  await devKey(page, "annx_dev_rep");
  const id = await openMaria(page);
  // Validate again (the previous test saved the plan), submit, and let the operator transmit it at once.
  expect((await page.request.post(`/api/annx/v1/transactions/${id}/validate`, { headers: REP })).status()).toBe(200);
  const submit = await page.request.post(`/api/annx/v1/transactions/${id}/submit`, { headers: REP });
  expect(submit.status()).toBe(200);
  const cid = submit.headers()["x-correlation-id"];
  expect(cid).toMatch(/^[0-9a-f]{32}$/);
  const run = await page.request.post("/api/annx/v1/transmission/runs", {
    headers: { Authorization: "Bearer annx_dev_operator" },
  });
  expect(run.status()).toBe(201);

  await page.reload();
  const attempts = page.getByTestId("attempts");
  await expect(attempts).toContainText("Submission");
  await expect(attempts).toContainText("accepted");
  await expect(attempts).toContainText("Transmission");
  await expect(attempts).toContainText(cid); // the same reference as the request that submitted it
});

test("a hosted LifeAnnx page returns to sign-in when the session ends", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email address").fill(QA_ADMIN_EMAIL);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign In", exact: true }).click();
  await expect(page).toHaveURL(/\/admin\/business-selection$/); // signed in before moving on
  await page.goto("/admin/lifeannx/cases");
  await expect(page.getByRole("heading", { name: "Cases" })).toBeVisible();

  const token = await page.evaluate(() => sessionStorage.getItem("annx.apiKey"));
  const end = await page.request.post("/api/annx/v1/auth/logout", { headers: { Authorization: `Bearer ${token}` } });
  expect(end.status()).toBe(204); // ended on the server, e.g. signed out in another tab

  await page.getByRole("link", { name: "Best-interest reviews" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByTestId("session-ended")).toContainText("Your session ended");
});
