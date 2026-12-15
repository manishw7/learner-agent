import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('immersive reading with Little Tutor and highlights', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Reading E2E')
  const upload = await request.post(`/api/projects/${project.id}/documents`, {
    multipart: {
      file: { name: 'attention.md', mimeType: 'text/markdown', buffer: Buffer.from('# Attention\nScaled dot-product attention divides by sqrt(d).') },
    },
  })
  expect(upload.ok()).toBeTruthy()
  const document = (await upload.json()).document
  await expect.poll(async () => {
    const docs = await (await request.get(`/api/projects/${project.id}/documents`)).json()
    return docs.documents[0]?.chunk_count ?? 0
  }, { timeout: 20_000 }).toBeGreaterThan(0)
  await page.goto(`/projects/${project.id}/reading/${document.id}`)
  await expect(page.getByText(/Scaled dot-product attention/).first()).toBeVisible()

  await page.getByPlaceholder(/Select text in the document/).fill('Scaled dot-product attention')
  await page.getByRole('button', { name: /Explain simply/ }).click()
  await expect(page.getByText(/Let's take one step at a time/)).toBeVisible({ timeout: 30_000 })

  await page.getByRole('button', { name: /Highlight passage/ }).click()
  await expect(page.getByText('Highlight saved')).toBeVisible()
})

test('imported skill is unapproved until approved', async ({ page }) => {
  await page.goto('/skills')
  await page.getByRole('button', { name: 'Import Markdown' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.locator('textarea').fill('---\nname: Imported Coach\npersona: true\n---\nAlways ask exactly one question.')
  await dialog.getByRole('button', { name: /Import as unapproved/ }).click()

  const card = page.locator('[data-skill="Imported Coach"]')
  await expect(card).toBeVisible()
  await expect(card.getByText('unapproved', { exact: true })).toBeVisible()
  await card.getByRole('button', { name: 'Approve' }).click()
  await expect(card.getByText('approved', { exact: true })).toBeVisible()
})
