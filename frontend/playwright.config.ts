// KI-045 browser suite (M9.1). Starts its own backend (AI disabled, fresh AI state, production rate limits) and a
// production frontend build pointed at it, so a running dev setup is never touched. Run: npx playwright test
// Uses the locally installed Chrome (channel "chrome"); no browser download is needed.
import os from "node:os";
import path from "node:path";
import { defineConfig } from "@playwright/test";

const API = Number(process.env.E2E_API_PORT ?? 8100);
const WEB = Number(process.env.E2E_WEB_PORT ?? 3200);
const PYTHON = process.env.E2E_PYTHON ?? path.join(__dirname, "..", "backend", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
export const API_URL = `http://localhost:${API}`;

export default defineConfig({
  testDir: "e2e",
  timeout: 180_000,
  expect: { timeout: 20_000 },
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: { baseURL: `http://localhost:${WEB}`, channel: "chrome", viewport: { width: 1440, height: 900 }, trace: "retain-on-failure" },
  webServer: [
    {
      command: `"${PYTHON}" -m uvicorn app.main:app --port ${API}`,
      cwd: path.join(__dirname, "..", "backend"),
      url: `${API_URL}/api/ready`,
      stdout: process.env.E2E_BACKEND_LOG ? "pipe" : "ignore",
      timeout: 120_000,
      reuseExistingServer: false,
      env: {
        ...process.env as Record<string, string>,
        PYTHONPATH: ".", AI_ENABLED: "false", AI_PREPARED_PATH: "", CORS_ORIGINS: `http://localhost:${WEB}`,
        AI_STATE_PATH: path.join(os.tmpdir(), `creaseiq-e2e-${Date.now()}.sqlite3`), RATE_LIMIT_ENABLED: "true",
      },
    },
    {
      command: `npx next build && npx next start -p ${WEB}`,
      url: `http://localhost:${WEB}`,
      timeout: 400_000,
      reuseExistingServer: false,
      env: { ...process.env as Record<string, string>, NEXT_PUBLIC_API_URL: API_URL, NEXT_DIST_DIR: ".next-e2e" },
    },
  ],
});
