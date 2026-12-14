import { defineConfig, devices } from '@playwright/test'

/** Runs the real application: the API with its database, and the built pages in front of it. */
export default defineConfig({
  testDir: 'tests',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: process.env.BASE_URL ?? 'http://localhost:5191',
    // PW_CHANNEL=chrome uses the installed Chrome instead of downloading a browser.
    channel: process.env.PW_CHANNEL,
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1280, height: 800 } } },
    { name: 'mobile', use: { ...devices['Pixel 7'], channel: process.env.PW_CHANNEL } },
  ],
  webServer: process.env.BASE_URL
    ? undefined
    : [
        {
          command: 'uv run alembic upgrade head && uv run uvicorn tallyclerk.api:app --port 8121',
          cwd: '../backend',
          url: 'http://localhost:8121/api/health',
          env: {
            DATABASE_URL: process.env.DATABASE_URL ?? 'sqlite:///data/e2e.sqlite',
            RUNS_PER_HOUR: '1000',
          },
        },
        {
          command: 'pnpm exec vite build && pnpm exec vite preview',
          url: 'http://localhost:5191',
          env: { API_URL: 'http://localhost:8121', VITE_SITE_URL: 'http://localhost:5191' },
        },
      ],
})
