import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('flashcards: generate, review and schedule', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Flashcard journey')
  await page.goto(`/projects/${project.id}/flashcards`)

  await page.getByRole('button', { name: 'Generate', exact: true }).first().click()
  const dialog = page.getByRole('dialog')
  await dialog.locator('input').first().fill('German dative articles')
  await dialog.getByRole('button', { name: 'Generate' }).click()
  await expect(page.getByText('Stub card question?')).toBeVisible({ timeout: 30_000 })

  await page.getByRole('button', { name: /Start review/ }).click()
  await expect(page).toHaveURL(/\/review/)
  await page.getByRole('button', { name: /Show answer/ }).click()
  await expect(page.getByText('Stub card answer.')).toBeVisible()
  await page.getByRole('button', { name: /^Good/ }).click()
  await expect(page.getByText('Review complete')).toBeVisible()
})

test('library: upload a document, index it and search it', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Library journey')
  await page.goto(`/projects/${project.id}/library`)

  await page.locator('input[type="file"]').setInputFiles({
    name: 'attention.md',
    mimeType: 'text/markdown',
    buffer: Buffer.from('# Attention\nSoftmax normalises attention scores. Masking hides future tokens.'),
  })
  await expect(page.getByText('attention.md', { exact: false }).first()).toBeVisible()
  await expect(page.getByText('indexed', { exact: true }).first()).toBeVisible({ timeout: 30_000 })

  await page.getByLabel('Search library').fill('softmax')
  await page.getByLabel('Search library').press('Enter')
  await expect(page.getByText(/Softmax normalises/).first()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText(/attention, /).first()).toBeVisible()
})
