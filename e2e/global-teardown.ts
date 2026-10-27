import { execSync } from "node:child_process";

// On Windows, Playwright's webServer teardown can leave the Python launcher and its uvicorn child running,
// which blocks the next run's port, so stop whatever still listens on the e2e ports. No-op elsewhere.
// (Old e2e databases are removed when the next run starts; see playwright.config.ts.)
export const E2E_PORTS = [8010, 5180];

export default function globalTeardown(): void {
  if (process.platform !== "win32") return;
  const ports = E2E_PORTS.join(",");
  try {
    execSync(
      `powershell -NoProfile -Command "Get-NetTCPConnection -State Listen -LocalPort ${ports} -ErrorAction SilentlyContinue | ` +
        `Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"`,
      { stdio: "ignore" },
    );
  } catch {
    /* nothing listening */
  }
}
