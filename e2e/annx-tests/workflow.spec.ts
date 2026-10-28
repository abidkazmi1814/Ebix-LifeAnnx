import { expect, test, type Page } from "@playwright/test";

// AC-TRN-01 (SPEC §6 exit criterion): a rep completes a new application from product choice to transmission without
// leaving Annx — with validation errors explained by (offline) AI, a passing validation, generated documents,
// submission with a confirmation number, a transmission run and the transmitted case.

const PDF = Buffer.from(
  "%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\n" +
    "endobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n",
);

async function signIn(page: Page, key: string, name: string) {
  await page.goto("/");
  await page.getByText("Developer sign-in (synthetic users)").click();
  await page.getByLabel("Demo user").selectOption(key);
  await page.getByRole("button", { name: "Use developer key" }).click();
  await expect(page.getByTestId("whoami")).toContainText(name);
}

async function section(page: Page, label: string) {
  await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: label }).click();
  await expect(page.getByTestId("wizard-section")).toContainText(label);
}

async function save(page: Page) {
  const version = page.getByTestId("data-version");
  const before = await version.innerText();
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(version).not.toHaveText(before); // the save is stored before moving on
}

test("a rep takes a new application from product choice to transmission", async ({ page, browser }) => {
  await signIn(page, "annx_dev_rep", "Alex Rivera");

  // 1. Product choice: only products the rep may sell in the state are offered (US-04).
  await page.getByRole("link", { name: "Status of Business" }).click();
  await page.getByRole("link", { name: "New application" }).click();
  await page.getByLabel("State").selectOption("CA");
  const offered = page.getByTestId("offered-products");
  await expect(offered).toContainText("EAC-FIA-7");
  await offered.locator("li", { hasText: "EAC-FIA-7 Horizon Index 7" }).getByRole("button", { name: "Start application" }).click();
  await expect(page.getByTestId("wizard-section")).toContainText("Plan");

  // 2. Validate waits for the required entries (user decision 2026-10-28): it is off and lists what is missing.
  const validateButton = page.getByTestId("validation").getByRole("button", { name: "Validate" });
  await expect(validateButton).toBeDisabled();
  await expect(page.getByTestId("validate-blocked")).toContainText("Plan type is required");
  await expect(page.getByTestId("section-needs")).toContainText("Plan type is required");

  // 3. Complete the wizard (progress is saved per section).
  await section(page, "Plan");
  await page.getByLabel("Plan type").selectOption("non_qualified");
  await page.getByLabel("Owner type").selectOption("individual");
  await save(page);

  await section(page, "Parties");
  await page.getByLabel("Owner first name").fill("Ruth");
  await page.getByLabel("Owner last name").fill("Example");
  await page.getByLabel("Date of birth").first().fill("1960-03-14");
  await page.getByLabel("Tax ID (last 4 digits only)").first().fill("1234");
  await page.getByLabel("Residence state").first().fill("CA");
  await page.getByRole("button", { name: "Add beneficiary" }).click();
  const ben = page.getByTestId("beneficiary");
  await ben.getByLabel("Name").fill("Sam Example");
  await ben.getByLabel("Relationship").selectOption("spouse");
  await ben.getByLabel("Percent").fill("100");
  await save(page);

  await section(page, "Payments");
  await page.getByLabel(/^Premium/).fill("1000"); // below the product minimum: a carrier rule fails at validation
  await page.getByLabel("Payment method").selectOption("check");
  await page.getByLabel("Replaces an existing policy?").selectOption("false");
  await save(page);

  await section(page, "Allocations and programs");
  await page.getByLabel("FIXED percent").fill("100");
  await save(page);

  await section(page, "Payout");
  await page.getByLabel("Payout option").selectOption("none_deferred");
  await save(page);

  await section(page, "Authorizations");
  await page.getByLabel("The client received and acknowledged the disclosure").check();
  await page.getByLabel("Application signed on").fill(new Date().toISOString().slice(0, 10));
  await save(page);

  await section(page, "Client questions");
  const q = (text: string) => page.getByTestId("client-question").filter({ hasText: text });
  await q("risk tolerance").getByLabel("Aggressive").check();
  await q("need this money").getByLabel("After 7 years").check();
  await q("liquid net worth").getByLabel("Less than 25%").check();
  await q("replace an existing").getByLabel("No").check();
  await save(page);

  await page.getByLabel("Requirement").selectOption("CLIENT_ID");
  await page.getByLabel("File").setInputFiles({ name: "client-id.pdf", mimeType: "application/pdf", buffer: PDF });
  await expect(page.getByTestId("requirements")).toContainText("complete");

  // 3b. Everything required is there, so Validate runs; the carrier rule fails, AI explains it, and the explanation
  // is accepted (US-05, US-06). The rep then corrects the premium.
  await expect(page.getByTestId("validate-blocked")).toHaveCount(0);
  await validateButton.click();
  await expect(page.getByTestId("validation-result")).toContainText("failed");
  await expect(page.getByTestId("submit-state")).toContainText("Not ready to submit");
  const ai = page.getByTestId("ai-nigo_explanation");
  await ai.getByRole("button", { name: "Ask AI" }).click();
  await expect(ai.getByTestId("ai-label")).toContainText("AI-generated");
  await expect(ai.getByTestId("ai-items")).toContainText("PROD-PREM-MIN");
  await ai.getByRole("button", { name: "Accept" }).click();
  await expect(ai.getByTestId("disposition")).toContainText("Accepted by Alex Rivera");
  await section(page, "Payments");
  await page.getByLabel(/^Premium/).fill("50000");
  await save(page);

  // 4. Validation passes: documents are generated; submit gives a confirmation number (US-07).
  await page.getByTestId("validation").getByRole("button", { name: "Validate" }).click();
  await expect(page.getByTestId("validation-result")).toContainText("passed");
  await expect(page.getByTestId("documents")).toContainText("Pre-filled application");
  await page.getByTestId("submit").click();
  const banner = page.getByTestId("status-banner");
  await expect(banner).toContainText("awaiting transmission");
  const number = (await banner.locator("strong").innerText()).trim();
  expect(number).toMatch(/^AX-\d{4}-\d{6}$/);

  // 5. The platform operator runs the (simulated) transmission.
  const ops = await (await browser.newContext()).newPage();
  await signIn(ops, "annx_dev_operator", "Quinn Harper");
  await ops.getByRole("link", { name: "Transmission", exact: true }).click();
  await ops.getByTestId("run").click();
  await expect(ops.getByTestId("run-result")).toContainText("1 case(s) transmitted");
  await expect(ops.getByTestId("outbound")).toContainText("DTCC-APP-SRS01-EAC01");

  // 6. The rep sees the case transmitted, with the whole story on the timeline.
  await page.reload();
  await expect(page.getByTestId("status-banner")).toContainText(`Transmitted to the carrier · ${number}`);
  const timeline = page.getByTestId("timeline");
  for (const kind of ["created", "validated", "ai_accepted", "attachment_added", "submitted", "transmitted"]) {
    await expect(timeline).toContainText(kind);
  }
});
