import { expect, test } from "@playwright/test";

// Smoke path: sign in → run check → AI explanation → accept → best-interest AI review.
test("case manager runs a readiness check, accepts an AI explanation and runs a best-interest AI review", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Demo user").selectOption("lax_dev_summit_cm");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByTestId("whoami")).toContainText("Priya Shah");

  // Run the readiness check on LA-1042 (term life, 6 blockers).
  await page.getByRole("link", { name: "LA-1042" }).click();
  await page.getByTestId("run-check").click();
  await expect(page.getByTestId("readiness-score")).toContainText("0");
  await expect(page.getByTestId("readiness-score")).toContainText("6 blockers");
  await expect(page.getByTestId("finding")).toHaveCount(6);

  // AI explanation: labeled, then accepted by a person.
  await page.getByTestId("ai-explain").click();
  const card = page.getByTestId("ai-output-card").first();
  await expect(card.getByTestId("ai-label")).toHaveText("AI-generated");
  await expect(card).toContainText("SIG-AGENT");
  await card.getByRole("button", { name: "Accept" }).click();
  await expect(card.getByTestId("ai-disposition")).toHaveText("accepted");
  await expect(page.getByTestId("timeline")).toContainText("AI output accepted");

  // Best-interest AI review on AN-2088 (FIA via 1035).
  await page.getByRole("link", { name: "Best-interest reviews" }).click();
  await page.getByRole("link", { name: "AN-2088" }).click();
  await expect(page.getByTestId("review-page")).toBeVisible();
  await page.getByTestId("ai-bi-review").click();
  const review = page.getByTestId("ai-output-card").first();
  await expect(review.getByTestId("ai-label")).toHaveText("AI-generated");
  await expect(review).toContainText("Documentation quality");
  await expect(review).toContainText("BI-RATIONALE");
  await expect(review).not.toContainText(/is suitable|approved/i);
});
