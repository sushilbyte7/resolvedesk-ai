import { defineConfig } from '@playwright/test'

// End-to-end tests run against the real stack: Django backend (SQLite,
// seeded) + Vite frontend. Both servers are started for you if they are
// not already running. One-time browser install: npx playwright install chromium
export default defineConfig({
  testDir: './tests',
  timeout: 60_000,
  workers: 1, // tests share one seeded database; keep them serial
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:5173',
    viewport: { width: 1440, height: 900 },
  },
  webServer: [
    {
      command:
        'cd ../backend && .venv/bin/python manage.py migrate --run-syncdb && ' +
        '.venv/bin/python manage.py seed && .venv/bin/python manage.py index_vectors && ' +
        '.venv/bin/python manage.py runserver 8000',
      url: 'http://localhost:8000/api/health/',
      reuseExistingServer: true,
      timeout: 180_000,
    },
    {
      command: 'npm run dev',
      url: 'http://localhost:5173',
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
})
