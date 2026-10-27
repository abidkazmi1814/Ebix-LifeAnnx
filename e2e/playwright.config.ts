import { defineConfig, devices } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

// Starts a throwaway backend (fresh SQLite file, seeded, offline AI) and the Vite dev server.
// Not in-memory SQLite: that shares one connection across threads and is unsafe under the page's parallel requests.
// The file name is fixed once in the main process (workers re-read this config and inherit the env var).
const root = path.resolve(__dirname, "..");
if (!process.env.LIFEANNX_E2E_DB) {
  // Main process: remove databases left by earlier runs (on Windows they stay locked until the server exits).
  for (const f of fs.readdirSync(os.tmpdir()).filter((n) => /^lifeannx-e2e-\d+\.db$/.test(n))) {
    fs.rmSync(path.join(os.tmpdir(), f), { force: true });
  }
}
const dbFile = (process.env.LIFEANNX_E2E_DB ??= path.join(os.tmpdir(), `lifeannx-e2e-${process.pid}.db`));
const python =
  process.env.LIFEANNX_PYTHON ??
  path.join(root, "backend", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const API_PORT = 8010;
const WEB_PORT = 5180;

export default defineConfig({
  testDir: "./tests",
  globalTeardown: "./global-teardown.ts",
  timeout: 60_000,
  // The first navigation waits for Vite's on-demand compile, which can exceed the 5 s default.
  expect: { timeout: 15_000 },
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: "retain-on-failure",
    ...devices["Desktop Chrome"],
  },
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port ${API_PORT}`,
      cwd: path.join(root, "backend"),
      url: `http://127.0.0.1:${API_PORT}/healthz`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: {
        LIFEANNX_DATABASE_URL: `sqlite:///${dbFile.replace(/\\/g, "/")}`,
        LIFEANNX_SEED_ON_STARTUP: "true",
        LIFEANNX_AI_PROVIDER: "offline",
        LIFEANNX_AI_JOBS_INLINE: "true",
      },
    },
    {
      command: `npx vite --port ${WEB_PORT} --strictPort --host 127.0.0.1`,
      cwd: path.join(root, "frontend"),
      url: `http://127.0.0.1:${WEB_PORT}`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: { LIFEANNX_API_URL: `http://127.0.0.1:${API_PORT}` },
    },
  ],
});
