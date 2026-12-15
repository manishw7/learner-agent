import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('practice is graded and the mistake reaches the journal', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Practice journey')
  await page.goto(`/projects/${project.id}/practice`)

  await page.getByRole('button', { name: 'Generate exercise' }).click()
  await expect(page.getByText(/Stub exercise: Which dative article/)).toBeVisible({ timeout: 30_000 })

  await page.getByPlaceholder('Reason it out here…').fill('der Mann')
  await page.getByRole('button', { name: 'Submit for grading' }).click()
  await expect(page.getByText('Graded result')).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText('50%').first()).toBeVisible()
  await expect(page.getByText(/saved to your mistake journal/)).toBeVisible()

  await page.getByRole('button', { name: /Add to review/ }).click()
  await expect(page.getByText('Mistake added to your review queue')).toBeVisible()

  await page.goto(`/projects/${project.id}/mistakes`)
  await expect(page.getByText(/Stub exercise: Which dative article/).first()).toBeVisible()
  await page.getByText(/Stub exercise: Which dative article/).first().click()
  await expect(page.getByText('Retest question')).toBeVisible()
  await page.getByRole('button', { name: /Mark resolved/ }).click()
  await expect(page.getByText('No open mistakes')).toBeVisible({ timeout: 15_000 })
})
