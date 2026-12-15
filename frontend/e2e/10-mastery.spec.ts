import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('mastery path generation, graph, node workspace, practice and cards', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Mastery E2E')
  await page.goto(`/projects/${project.id}/mastery`)

  await page.getByRole('button', { name: /Generate your first path|Generate path/ }).first().click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Generate' }).click()

  await expect(page.getByRole('button', { name: /Knowledge point Stub Foundations/ })).toBeVisible({ timeout: 30_000 })
  await expect(page.getByRole('button', { name: /Knowledge point Stub Application/ })).toBeVisible()

  await page.getByRole('button', { name: /Knowledge point Stub Foundations/ }).click()
  const nodeDialog = page.getByRole('dialog', { name: 'Stub Foundations' })
  await expect(nodeDialog).toBeVisible()
  await expect(nodeDialog.getByText('0 evidence events')).toBeVisible()

  await nodeDialog.getByRole('button', { name: 'Generate practice' }).click()
  await expect(page.getByText(/Stub exercise: Which dative article/)).toBeVisible({ timeout: 30_000 })
  await page.getByPlaceholder('Your answer…').fill('dem')
  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  await expect(page.getByText(/Score: 50%/)).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText('1 evidence events')).toBeVisible()

  await nodeDialog.getByRole('button', { name: 'Create review cards' }).click()
  await expect(page.getByText(/1 review card\(s\) added/)).toBeVisible({ timeout: 30_000 })
})
