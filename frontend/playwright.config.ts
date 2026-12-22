import { defineConfig } from '@playwright/test'
import { backendPort, baseURL, dataDir, pythonExecutable, stubPort } from './e2e/env'

const childEnv: Record<string, string> = {
  PATH: process.env.PATH ?? '/usr/bin:/bin',
  HOME: process.env.HOME ?? '',
  LEARNER_DATA_DIR: dataDir,
  LEARNER_OLLAMA_URL: `http://127.0.0.1:${stubPort}`,
}

export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  globalSetup: './e2e/global-setup',
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'e2e/.report' }]],
  use: {
    baseURL,
    channel: (process.env.PW_CHANNEL as 'chrome' | 'chromium' | 'webkit' | 'firefox' | undefined) ?? 'chrome',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',
    viewport: { width: 1440, height: 900 },
  },
  webServer: [
    {
      command: `${pythonExecutable} ../backend/tests/ollama_stub.py --port ${stubPort} --delay 0.03`,
      url: `http://127.0.0.1:${stubPort}/api/tags`,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: `${pythonExecutable} -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port ${backendPort}`,
      url: `${baseURL}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: childEnv,
    },
  ],
})
