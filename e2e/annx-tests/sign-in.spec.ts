import { expect, test } from "@playwright/test";
import { QA_EMAIL } from "../annx.config";

// The Ebix LifeAnnx sign-in page against the real backend: email/password with a provisioned account, sign-out,
// a protected page after sign-out, the reset request, and the SSO option (not configured in this environment).
const PASSWORD = process.env.ANNX_E2E_PASSWORD ?? "";

test("a provisioned user signs in with email and password and signs out", async ({ page }) => {
  await page.goto("/transactions");
  await expect(page).toHaveURL(/\/login$/); // protected page → sign-in
  await expect(page.getByTestId("product-name")).toHaveText("Ebix LifeAnnx");
  await expect(page).toHaveTitle("Sign in · Ebix LifeAnnx");

  await page.getByLabel("Email address").fill(QA_EMAIL);
  await page.getByLabel("Password", { exact: true }).fill("Wrong!pass9");
  await page.getByRole("button", { name: "Sign In", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("The email or password is incorrect.");

  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Show" }).click();
  await expect(page.getByLabel("Password", { exact: true })).toHaveAttribute("type", "text");
  await page.getByRole("button", { name: "Sign In", exact: true }).click();
  await expect(page.getByTestId("whoami")).toContainText("QA Tester");
  const token = await page.evaluate(() => sessionStorage.getItem("annx.apiKey"));
  expect(token).toMatch(/^annx_s_/);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign In", exact: true })).toBeVisible();
  const after = await page.request.get("/api/annx/v1/me", { headers: { Authorization: `Bearer ${token}` } });
  expect(after.status()).toBe(401); // the session ended on the server too
});

test("forgot password and SSO options", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByTestId("sso-button")).toBeDisabled();
  await expect(page.getByText("SSO is not set up for this environment yet.")).toBeVisible();
  const start = await page.request.get("/api/annx/v1/auth/sso/start", { maxRedirects: 0 });
  expect(start.status()).toBe(302);
  expect(start.headers()["location"]).toContain("/login?sso_error=SSO%20is%20not%20configured");

  await page.getByRole("link", { name: "Forgot password?" }).click();
  await page.getByLabel("Email address").fill(QA_EMAIL);
  await page.getByRole("button", { name: "Send reset link" }).click();
  await expect(page.getByTestId("reset-sent")).toContainText("valid 24 hours");
});
