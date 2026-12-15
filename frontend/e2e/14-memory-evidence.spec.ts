import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('memory evidence modal links a summary to its underlying records', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Evidence E2E')
  const run = await request.post(`/api/projects/${project.id}/capabilities/practice/run`, { data: { kind: 'quiz' } })
  expect(run.ok()).toBeTruthy()
  const exercise = (await run.json()).output.exercise
  const attempt = await request.post(`/api/exercises/${exercise.id}/attempts`, { data: { answer: 'definitely wrong' } })
  const mistakeId = (await attempt.json()).mistake_id
  expect(mistakeId).toBeTruthy()
  await request.post(`/api/mistakes/${mistakeId}/make-card`)

  await page.goto(`/memory?project_id=${project.id}`)
  const memory = page.locator('[data-memory-id]').filter({ hasText: 'Mistake in' }).first()
  await expect(memory).toBeVisible()
  await memory.getByRole('button', { name: 'Memory evidence' }).click()

  const dialog = page.getByRole('dialog', { name: 'Memory evidence' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByText('Direct observation from a learning event')).toBeVisible()
  await expect(dialog.getByText('mistake', { exact: true }).first()).toBeVisible()
  await expect(dialog.getByText('flashcard', { exact: true })).toBeVisible()
  await expect(dialog.getByText('How it influences teaching')).toBeVisible()
})
