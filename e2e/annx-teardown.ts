import { execSync } from "node:child_process";

// Same reason as global-teardown.ts: on Windows the Python launcher and its uvicorn child can outlive Playwright's
// webServer teardown, so stop whatever still listens on the Annx e2e ports. No-op elsewhere.
const PORTS = [8110, 5290];

export default function annxTeardown(): void {
  if (process.platform !== "win32") return;
  try {
    execSync(
      `powershell -NoProfile -Command "Get-NetTCPConnection -State Listen -LocalPort ${PORTS.join(",")} ` +
        `-ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ` +
        `ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"`,
      { stdio: "ignore" },
    );
  } catch {
    /* nothing listening */
  }
}
