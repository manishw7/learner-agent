import { expect, test } from './fixtures'

test.describe('first run', () => {
  test.use({ onboarding: true })

  test('first run offers the tour, the tour navigates the real UI, and progress resumes', async ({ page }) => {
  await page.goto('/')
  const welcome = page.getByRole('dialog', { name: 'Welcome to Learner Agent' })
  await expect(welcome).toBeVisible()
  await welcome.getByRole('button', { name: /Take the guided tour/ }).click()

  const tour = page.getByRole('dialog', { name: 'Guided tour' })
  await expect(tour).toBeVisible()
  await expect(tour.getByText('One workspace for every subject')).toBeVisible()
  await tour.getByRole('button', { name: /Next/ }).click()
  await expect(tour.getByText('Home', { exact: true })).toBeVisible()
  await tour.getByRole('button', { name: /Next/ }).click()
  await expect(tour.getByText('Learning structures')).toBeVisible()

  await page.keyboard.press('Escape')
  await expect(tour).toBeHidden()
  await page.goto('/help')
  await expect(page.getByText(/resumable at step/i)).toBeVisible()
  })
})

test('IELTS getting-started tour follows the real workspace', async ({ page, request }) => {
  const created = await request.post('/api/ielts/projects', { data: { target_overall: 7 } })
  expect(created.ok()).toBeTruthy()
  const project = (await created.json()).project
  await page.goto(`/projects/${project.id}/ielts`)
  await page.getByRole('button', { name: /Getting-started tour/ }).click()
  const tour = page.getByRole('dialog', { name: 'Guided tour' })
  await expect(tour.getByText('Your IELTS workspace')).toBeVisible()
  await tour.getByRole('button', { name: /Next/ }).click()
  await expect(tour.getByText('Five work areas')).toBeVisible()
  await tour.getByRole('button', { name: /Next/ }).click()
  await expect(page).toHaveURL(/tab=writing/)
  await expect(tour.getByText('Writing Task 1 and 2')).toBeVisible()
})
