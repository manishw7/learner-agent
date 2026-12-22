import path from 'node:path'

const runId = process.env.E2E_RUN_ID ?? `${new Date().toISOString().replace(/[^0-9]/g, '').slice(0, 14)}-${process.pid}`

export const backendPort = Number(process.env.E2E_BACKEND_PORT ?? 8010)
export const secondPort = Number(process.env.E2E_SECOND_PORT ?? 8011)
export const stubPort = Number(process.env.E2E_STUB_PORT ?? 11500)
export const dataDir = process.env.LEARNER_E2E_DIR ?? path.resolve(process.cwd(), 'e2e/.tmp', `run-${runId}`)
// Workers are separate processes. Share the exact directory chosen by the main
// process (which loads this module while reading the Playwright config).
if (!process.env.LEARNER_E2E_DIR) process.env.LEARNER_E2E_DIR = dataDir
export const baseURL = `http://127.0.0.1:${backendPort}`
export const stubURL = `http://127.0.0.1:${stubPort}`
export const pythonExecutable = process.env.LEARNER_PYTHON ?? '../.venv/bin/python'
