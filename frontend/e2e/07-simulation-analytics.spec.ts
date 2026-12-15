import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('simulation: commit before the outcome, then see coach feedback', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Simulation journey')
  await page.goto(`/projects/${project.id}/simulations`)

  await page.getByRole('button', { name: 'New simulation' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Create' }).click()
  await expect(page.getByText('Stub café decision').first()).toBeVisible({ timeout: 30_000 })

  const boxes = page.locator('textarea')
  await boxes.nth(0).fill('I would politely order coffee and cake in German.')
  await boxes.nth(1).fill('The waiter understands and brings both.')
  await boxes.nth(2).fill('I might mix up articles or numbers.')
  await boxes.nth(3).fill('Whether the cake is available.')
  await page.getByRole('button', { name: /Lock my decision/ }).click()
  await expect(page.getByRole('heading', { name: 'Outcome revealed' })).toBeVisible({ timeout: 30_000 })
  await expect(page.getByText(/decision quality 60%/)).toBeVisible()
  await expect(page.getByText(/The waiter understood/)).toBeVisible()
})

test('analytics shows evidence categories without inventing mastery', async ({ page, request }) => {
  const project = await createProject(request, 'Analytics journey')
  await page.goto(`/projects/${project.id}/analytics`)
  await expect(page.getByText('What the evidence says')).toBeVisible()
  await expect(page.getByText(/Mastery estimate \(AI\)/i)).toBeVisible()
  await expect(page.getByText(/Verified assessments/i).first()).toBeVisible()
  await expect(page.getByText(/Four kinds of evidence/i)).toBeVisible()
})
