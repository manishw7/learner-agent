import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('book reader generates sections and advances across chapter boundaries', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Books E2E')
  const upload = await request.post(`/api/projects/${project.id}/documents`, {
    multipart: {
      file: {
        name: 'attention.md',
        mimeType: 'text/markdown',
        buffer: Buffer.from('# Attention\nSoftmax normalises attention scores. Masking hides future tokens.'),
      },
    },
  })
  expect(upload.ok()).toBeTruthy()
  const document = (await upload.json()).document
  await expect.poll(async () => {
    const documents = await (await request.get(`/api/projects/${project.id}/documents`)).json()
    return documents.documents[0]?.chunk_count ?? 0
  }, { timeout: 20_000 }).toBeGreaterThan(0)

  const created = await request.post(`/api/projects/${project.id}/books`, { data: { document_ids: [document.id] } })
  expect(created.ok()).toBeTruthy()
  const book = (await created.json()).book
  await page.goto(`/books/${book.id}`)
  await expect(page.getByRole('heading', { name: 'Stub Section 1.1' })).toBeVisible()

  await page.getByRole('button', { name: 'Write section' }).click()
  await expect(page.getByRole('heading', { name: 'Stub Section 1.1' })).toBeVisible()
  await expect(page.getByText(/deterministic test stub/)).toBeVisible({ timeout: 30_000 })
  await page.getByRole('button', { name: 'Read', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Stub Section 1.2' })).toBeVisible()

  await page.getByRole('button', { name: 'Write section' }).click()
  await expect(page.getByText(/deterministic test stub/)).toBeVisible({ timeout: 30_000 })
  await page.getByRole('button', { name: 'Read', exact: true }).click()
  // Crossing from chapter 1's last section into chapter 2's first section.
  await expect(page.getByRole('heading', { name: 'Stub Section 2.1' })).toBeVisible()
})
