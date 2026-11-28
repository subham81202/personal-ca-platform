import { defineConfig } from "@playwright/test";
import { randomUUID } from "node:crypto";

const app = "http://127.0.0.1:15173";
const api = "http://127.0.0.1:18080";
const token = randomUUID();

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  reporter: "list",
  use: {
    baseURL: app,
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "python -m uvicorn app.main:app --host 127.0.0.1 --port 18080",
      cwd: "../backend",
      env: { APP_ENV: "development", CORS_ORIGINS: app, DEV_AUTH_BYPASS_SECRET: token, LIVE_FILING_ENABLED: "false" },
      url: api + "/api/v1/health",
      reuseExistingServer: false,
    },
    {
      command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 15173 --strictPort",
      env: { VITE_DEV_AUTH_TOKEN: token, VITE_API_BASE_URL: api + "/api/v1" },
      url: app,
      reuseExistingServer: false,
    },
  ],
});
