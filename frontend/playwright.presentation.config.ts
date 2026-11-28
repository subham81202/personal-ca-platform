import { defineConfig } from '@playwright/test';

// Presentation checks run without the API/database. Workspace responses are explicit fixtures.
export default defineConfig({
  testDir: './e2e',
  testMatch: ['landing.spec.ts', 'presentation.spec.ts'],
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:15174',
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
    trace: 'retain-on-failure',
  },
  webServer: {
    command: 'node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 15174 --strictPort',
    url: 'http://127.0.0.1:15174',
    reuseExistingServer: false,
  },
});
