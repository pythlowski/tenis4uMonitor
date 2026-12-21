import { defineConfig, devices } from '@playwright/test';

/** One smoke test against the dev server; the API is mocked in the test (no backend needed). */
export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: process.env['CI'] ? 1 : 0,
  use: { baseURL: 'http://localhost:4300', locale: 'pl-PL', timezoneId: 'Europe/Warsaw' },
  projects: [
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 900 } } },
  ],
  webServer: {
    command: 'npx ng serve --port 4300',
    url: 'http://localhost:4300',
    reuseExistingServer: !process.env['CI'],
    timeout: 120_000,
  },
});
