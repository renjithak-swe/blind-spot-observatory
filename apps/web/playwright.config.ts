import { defineConfig, devices } from "@playwright/test";

// Security regression tests (M02-S1A). They run the production build through `vite preview`;
// every /api call is answered from synthetic fixtures inside the test, so no backend is needed.
const PORT = 4173;
const DEV_PORT = 5174; // `vite dev`: React StrictMode double-mounts effects only in development

export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    trace: "retain-on-failure",
    launchOptions: { args: ["--mute-audio"] },
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    {
      name: "chromium-dev-strictmode",
      grep: /@lifecycle/,
      use: { ...devices["Desktop Chrome"], baseURL: `http://127.0.0.1:${DEV_PORT}` },
    },
  ],
  webServer: [
    {
      command: `npm run build && npx vite preview --host 127.0.0.1 --port ${PORT} --strictPort`,
      url: `http://127.0.0.1:${PORT}`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    {
      // Polling: no inotify watchers needed (hosts with low fs.inotify limits fail with ENOSPC).
      command: `CHOKIDAR_USEPOLLING=1 CHOKIDAR_INTERVAL=2000 npx vite --host 127.0.0.1 --port ${DEV_PORT} --strictPort`,
      url: `http://127.0.0.1:${DEV_PORT}`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
});
