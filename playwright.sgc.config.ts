import { defineConfig, devices } from '@playwright/test';

/**
 * E2E do BI SGC.
 * Pré-requisitos locais:
 *   python manage.py migrate
 *   python manage.py seed_demo
 *   python manage.py seed_sgc_demo
 *   python manage.py tailwind build
 */
export default defineConfig({
  testDir: './tests/e2e/sgc',
  testMatch: 'bi_sgc.spec.ts',
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:8014',
    locale: 'pt-BR',
    trace: 'retain-on-failure',
  },
  webServer: {
    command: '".venv/Scripts/python.exe" manage.py runserver 127.0.0.1:8014 --noreload',
    url: 'http://127.0.0.1:8014/accounts/login/',
    reuseExistingServer: false,
    timeout: 120_000,
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
