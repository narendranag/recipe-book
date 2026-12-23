import { defineConfig, devices } from "@playwright/test";

// End to end in Playwright's bundled Chromium and WebKit, against the production build served by
// workerd (`vite preview`).
//   just e2e      on port 4318, reusing a server already up there
//   E2E_DEPLOY=1  deploy mode (scripts/e2e-deploy.sh, run by `just verify`): a fresh server on E2E_PORT
// E2E_PREBUILT=1 skips the build when dist/ is already this code's.
const deploy = process.env.E2E_DEPLOY === "1";
const port = deploy ? Number(process.env.E2E_PORT ?? 4319) : 4318;
const build = process.env.E2E_PREBUILT === "1" ? "" : "pnpm run build && ";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: true,
  retries: 0,
  workers: Number(process.env.FLEET_E2E_WORKERS ?? 4),
  reporter: "list",
  use: {
    baseURL: `http://localhost:${port}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } },
  ],
  webServer: {
    command: `${build}pnpm exec vite preview --port ${port} --strictPort`,
    url: `http://localhost:${port}/api/health`,
    reuseExistingServer: !deploy,
    timeout: 180_000,
  },
});
