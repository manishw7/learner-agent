import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('question bank: create, attempt, flashcard and AI generation', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Questions E2E')
  await page.goto(`/projects/${project.id}/questions`)

  await page.getByRole('button', { name: 'New question' }).first().click()
  const dialog = page.getByRole('dialog')
  await dialog.locator('textarea').first().fill('What is the dative article for Mann?')
  await dialog.locator('textarea').nth(1).fill('dem')
  await dialog.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByText('What is the dative article for Mann?')).toBeVisible()

  await page.getByText('What is the dative article for Mann?').click()
  const workspace = page.getByRole('dialog', { name: 'Question workspace' })
  await workspace.locator('textarea').fill('der Mann')
  await workspace.getByRole('button', { name: 'Submit answer' }).click()
  await expect(workspace.getByText(/Score 60%/)).toBeVisible({ timeout: 30_000 })

  await workspace.getByRole('button', { name: 'Make flashcard' }).click()
  await expect(page.getByText('Flashcard created')).toBeVisible()
  await page.keyboard.press('Escape')

  await page.getByRole('button', { name: 'Generate', exact: true }).first().click()
  const generateDialog = page.getByRole('dialog')
  await generateDialog.locator('input').first().fill('German cases')
  await generateDialog.getByRole('button', { name: 'Generate' }).click()
  await expect(page.getByText('Stub bank question: what is the dative article for Mann?')).toBeVisible({ timeout: 30_000 })
})
