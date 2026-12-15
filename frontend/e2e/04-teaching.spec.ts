import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('streaming Socratic exchange, hint level, cancellation and session summary', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Teaching journey')
  await page.goto(`/projects/${project.id}/teach`)

  await page.getByRole('button', { name: 'New session' }).first().click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Start session' }).click()
  await expect(page).toHaveURL(/session=\d+/)

  const composer = page.getByRole('textbox', { name: 'Message' })
  await composer.fill('Teach me German word order.')
  await page.getByRole('button', { name: 'Send message' }).click()
  await expect(page.getByText(/Quick check: in/)).toBeVisible({ timeout: 30_000 })

  await page.getByLabel('Hint level').selectOption('1')
  await composer.fill('I am stuck. Give me a hint about verb position.')
  await page.getByRole('button', { name: 'Send message' }).click()
  await expect(page.getByText('hint 1', { exact: true })).toBeVisible({ timeout: 30_000 })

  const cancelText = `Cancel me ${Date.now()}`
  await composer.fill(cancelText)
  await page.getByRole('button', { name: 'Send message' }).click()
  await expect(page.getByText('Thinking locally…')).toBeVisible()
  // Wait until the first token actually reached the browser, so cancellation
  // has partial output to persist (deterministic, not time-based).
  await expect(page.getByText('Thinking locally…')).toBeHidden({ timeout: 15_000 })
  await page.getByRole('button', { name: 'Stop generating' }).click()
  await expect(page.getByText('stopped', { exact: true })).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText(cancelText, { exact: true })).toHaveCount(1)

  await page.getByRole('button', { name: 'End session' }).click()
  await expect(page.getByText('Session summary')).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText(/We practised German word order/)).toBeVisible()
})
