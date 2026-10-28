import { defineConfig, devices } from "@playwright/test";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

// Annx end-to-end test (increment 10). Run: npx playwright test -c annx.config.ts
// Starts a throwaway Annx API (fresh annx_e2e_*.db SQLite file, migrated and seeded, offline AI, its own outbox
// folder) and the annx-web dev server on their own ports, so it never touches annx_dev.db or the running servers.
const root = path.resolve(__dirname, "..");
if (!process.env.ANNX_E2E_DB) {
  for (const f of fs.readdirSync(os.tmpdir()).filter((n) => /^annx_e2e_\d+\.db$/.test(n))) {
    fs.rmSync(path.join(os.tmpdir(), f), { force: true });
  }
}
const dbFile = (process.env.ANNX_E2E_DB ??= path.join(os.tmpdir(), `annx_e2e_${process.pid}.db`));
const outbox = path.join(os.tmpdir(), `annx_e2e_outbox_${process.pid}`);
// A QA sign-in account with a password made up for this run only (never written to a file).
export const QA_EMAIL = "qa.e2e@ebix.example";
// A QA administrator with both businesses (unified platform, plan U4); same run-only password.
export const QA_ADMIN_EMAIL = "qa.admin@ebix.example";
process.env.ANNX_E2E_PASSWORD ??= `Qa!${crypto.randomBytes(9).toString("base64url")}7a`;
const python =
  process.env.LIFEANNX_PYTHON ??
  path.join(root, "backend", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
export const ANNX_API_PORT = 8110;
export const ANNX_WEB_PORT = 5290;
const annxEnv = {
  ANNX_ENV: "test",
  ANNX_DATABASE_URL: `sqlite:///${dbFile.replace(/\\/g, "/")}`,
  ANNX_OUTBOX_DIR: outbox,
  ANNX_AI_PROVIDER: "offline",
};

export default defineConfig({
  testDir: "./annx-tests",
  globalTeardown: "./annx-teardown.ts",
  timeout: 120_000,
  expect: { timeout: 15_000 },
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: `http://localhost:${ANNX_WEB_PORT}`, trace: "retain-on-failure", ...devices["Desktop Chrome"] },
  webServer: [
    {
      command:
        `"${python}" -m annx db upgrade && "${python}" -m annx db seed && ` +
        `"${python}" -m annx auth provision --email ${QA_EMAIL} --name "QA Tester" --partner SRS01 --home BOS ` +
        `--persona "Sales rep" --roles "Sales rep" --password --sso && ` +
        `"${python}" -m annx auth provision --email ${QA_ADMIN_EMAIL} --name "QA Administrator" --partner SRS01 ` +
        `--home SRS --persona "Firm administrator" --roles "Firm administrator" --password && ` +
        `"${python}" -m annx auth grant --email ${QA_ADMIN_EMAIL} --business life,annuity && ` +
        `"${python}" -m uvicorn annx.main:create_app --factory --host 127.0.0.1 --port ${ANNX_API_PORT}`,
      cwd: path.join(root, "backend"),
      url: `http://127.0.0.1:${ANNX_API_PORT}/healthz`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: { ...annxEnv, ANNX_INITIAL_PASSWORD: process.env.ANNX_E2E_PASSWORD },
    },
    {
      command: `npx vite --port ${ANNX_WEB_PORT} --strictPort --host 127.0.0.1`,
      cwd: path.join(root, "annx-web"),
      url: `http://127.0.0.1:${ANNX_WEB_PORT}`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: { ANNX_API_URL: `http://127.0.0.1:${ANNX_API_PORT}` },
    },
  ],
});
