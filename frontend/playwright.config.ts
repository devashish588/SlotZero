import { defineConfig, devices } from '@playwright/test'

// Runs against a real backend (uvicorn) and the production build (vite preview).
// Needs E2E_DATABASE_URL pointing at a migrated, seeded database.
const databaseUrl = process.env.E2E_DATABASE_URL ?? 'postgresql+psycopg://postgres@localhost:54329/slotzero'

export default defineConfig({
  testDir: './e2e',
  globalSetup: './e2e/global-setup.ts',
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: 'http://localhost:4173',
    trace: 'off',
    actionTimeout: 10_000,
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'phone', use: { ...devices['Pixel 7'] } },
  ],
  webServer: [
    {
      command: 'uv run uvicorn app.main:app --port 8000',
      cwd: '../backend',
      url: 'http://localhost:8000/api/health',
      reuseExistingServer: false, // a leftover server could be running old code
      env: { DATABASE_URL: databaseUrl, SLOTZERO_ENV: 'test', UV_SYSTEM_CERTS: '1' },
      timeout: 60_000,
    },
    {
      command: 'npm run build && npm run preview -- --strictPort',
      url: 'http://localhost:4173',
      reuseExistingServer: false, // a leftover server could be running old code
      timeout: 120_000,
    },
  ],
})
