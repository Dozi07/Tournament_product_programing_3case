import { defineConfig, devices } from '@playwright/test'

const live = process.env.PLAYWRIGHT_LIVE === 'true'
const mockPort = 4174
const mockUrl = `http://127.0.0.1:${mockPort}`

export default defineConfig({
  testDir: './e2e',
  testMatch: live ? 'live-flow.spec.ts' : 'synthetic-flow.spec.ts',
  timeout: 30_000,
  fullyParallel: true,
  reporter: 'list',
  use: {
    baseURL: live ? 'http://127.0.0.1:8000' : mockUrl,
    channel: process.env.PLAYWRIGHT_CHANNEL,
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
  webServer: live ? undefined : {
    command: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${mockPort} --strictPort`,
    url: mockUrl,
    reuseExistingServer: false,
    env: { VITE_ENABLE_MOCKS: 'true' },
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],
})
