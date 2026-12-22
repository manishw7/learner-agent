import { spawn } from 'node:child_process'
import { dataDir, pythonExecutable, secondPort, stubPort } from './env'
import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('a second application process reads the same persisted data', async ({ page, request }) => {
  test.setTimeout(90_000)
  const project = await createProject(request, 'Restart persistence')

  const child = spawn(
    pythonExecutable,
    ['-m', 'uvicorn', 'app.main:app', '--app-dir', '../backend', '--host', '127.0.0.1', '--port', String(secondPort)],
    {
      cwd: process.cwd(),
      env: {
        PATH: process.env.PATH ?? '/usr/bin:/bin',
        HOME: process.env.HOME ?? '',
        LEARNER_DATA_DIR: dataDir,
        LEARNER_OLLAMA_URL: `http://127.0.0.1:${stubPort}`,
      },
      stdio: 'ignore',
    },
  )
  try {
    let healthy = false
    for (let attempt = 0; attempt < 60; attempt += 1) {
      try {
        const response = await fetch(`http://127.0.0.1:${secondPort}/api/health`)
        if (response.ok) { healthy = true; break }
      } catch {
        // server still starting
      }
      await new Promise((resolve) => setTimeout(resolve, 250))
    }
    expect(healthy).toBe(true)
    const response = await fetch(`http://127.0.0.1:${secondPort}/api/projects`)
    const payload = await response.json()
    expect(payload.projects.some((entry: { id: number }) => entry.id === project.id)).toBe(true)

    await page.goto(`/projects/${project.id}`)
    await expect(page.getByRole('heading', { level: 1 })).toContainText(project.name)
  } finally {
    child.kill('SIGTERM')
  }
})
