import { expect, test, type Page } from "@playwright/test";

// PRD gap assessment, Phase 3, against the real backend: an advisor starts a life case from the catalogue, completes
// the guided application, and the LifeAnnx readiness check on the case finds no blockers.

async function devKey(page: Page, key: string) {
  await page.goto("/login");
  await page.getByText("Developer sign-in (synthetic users)").click();
  await page.getByLabel("API key").fill(key);
  await page.getByRole("button", { name: "Use developer key" }).click();
  await expect(page).toHaveURL(/\/admin\/lifeannx$/); // life-only user
}

async function saveAndContinue(page: Page, nextStep: string) {
  await page.getByRole("button", { name: "Save and continue" }).click();
  await expect(page.getByTestId("life-step")).toContainText(nextStep);
}

test("an advisor creates a life case from the catalogue and completes it", async ({ page }) => {
  await devKey(page, "lax_dev_summit_advisor");
  // The dashboard's "Create new application" button opens the life workflow (not the annuity one).
  await page.getByTestId("life-new-application").click();
  await expect(page).toHaveURL(/\/admin\/lifeannx\/new$/);
  await expect(page.getByRole("heading", { name: "New life case" })).toBeVisible();
  await page.getByRole("radio", { name: /Level Term 20/ }).check();
  await page.getByRole("button", { name: "Create case and continue" }).click();
  await expect(page).toHaveURL(/\/admin\/lifeannx\/cases\/[^/]+\/application$/);
  await expect(page.getByTestId("life-step")).toContainText("Insured and owner");

  await page.getByLabel("Insured full name").fill("Robin Example");
  await page.getByLabel("Date of birth").fill("1980-03-15");
  await page.getByLabel("Stated age").fill("46");
  await page.getByLabel("State (e.g. OH)").fill("ZZ");
  await page.getByRole("button", { name: "Save and continue" }).click();
  await expect(page.getByTestId("life-field-errors")).toContainText("state"); // checked on the server
  await page.getByLabel("State (e.g. OH)").fill("OH");
  await saveAndContinue(page, "Policy and payment");

  await page.getByLabel("Application signed on").fill("2026-10-20");
  await page.getByLabel("Face amount (USD)").fill("500000");
  await page.getByLabel("Term (years)").fill("20");
  await page.getByLabel("Premium payment").selectOption("eft");
  await saveAndContinue(page, "Beneficiaries");

  await page.getByRole("button", { name: "Add primary beneficiary" }).click();
  const primary = page.getByTestId("bene-primary");
  await primary.getByLabel("Name").fill("Casey Example");
  await primary.getByLabel("Relationship").fill("spouse");
  await primary.getByLabel("Share %").fill("100");
  await saveAndContinue(page, "Health");

  await page.getByTestId("health-H1").getByLabel("No").check();
  await page.getByTestId("health-H4").getByLabel("No").check();
  await saveAndContinue(page, "Producer and replacement");

  await page.getByLabel("Producer NPN").fill("90000001");
  await page.getByLabel("The producer is appointed with the carrier").check();
  await saveAndContinue(page, "Signatures and forms");

  for (const label of ["Agent signed", "Insured signed", "Owner signed", "HIPAA authorization signed",
                       "EFT authorization signed"]) {
    await page.getByLabel(label).check();
  }
  await saveAndContinue(page, "Review");
  await expect(page.getByTestId("life-review")).toContainText("Robin Example");
  await expect(page.getByTestId("life-review")).toContainText("Casey Example 100%");

  await page.getByTestId("life-open-case").click();
  await expect(page).toHaveURL(/\/admin\/lifeannx\/cases\/[^/]+$/);
  await page.getByRole("button", { name: "Run readiness check" }).click();
  await expect(page.getByTestId("readiness-score")).toContainText("0 blockers");
});
