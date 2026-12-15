import { expect, test } from './fixtures'

test('IELTS workspace: writing bands, speaking limits, reading, plan and mock', async ({ page, request }) => {
  test.setTimeout(180_000)
  const created = await request.post('/api/ielts/projects', {
    data: { target_overall: 7, test_date: '2027-03-01', weekly_hours: 6 },
  })
  expect(created.ok()).toBeTruthy()
  const project = (await created.json()).project
  await page.goto(`/projects/${project.id}/ielts`)
  await expect(page.getByText(/Score honesty/)).toBeVisible()

  await page.getByRole('tab', { name: 'Writing' }).click()
  await page.getByPlaceholder('Write your essay…').fill(
    'Many people argue that universities should teach only academic subjects. In my view both academic knowledge and practical skills matter, but their balance depends on the field. '.repeat(3),
  )
  await page.getByRole('button', { name: /Get criterion feedback/ }).click()
  await expect(page.getByText('AI-estimated bands')).toBeVisible({ timeout: 60_000 })
  await expect(page.getByText(/not an official/i).first()).toBeVisible()

  await page.getByRole('tab', { name: 'Speaking' }).click()
  await page.getByPlaceholder(/Speak out loud/).fill(
    'I learned to cook during the pandemic, and it taught me patience, planning and how to recover when a recipe goes wrong. I still practise every weekend.',
  )
  await page.getByRole('button', { name: /Assess my speaking/ }).click()
  await expect(page.getByText('Not assessed: text only')).toBeVisible({ timeout: 60_000 })

  await page.getByRole('tab', { name: 'Reading & Listening' }).click()
  await page.getByRole('button', { name: /Generate passage/ }).click()
  await expect(page.getByText('Stub Reading Passage')).toBeVisible({ timeout: 60_000 })

  await page.getByRole('tab', { name: 'Plan & Mock' }).click()
  await expect(page.getByText("This week's plan")).toBeVisible()
  await page.getByRole('button', { name: /Start mock/ }).click()
  await expect(page.getByText('30:00')).toBeVisible({ timeout: 30_000 })
  await page.getByLabel(/Answer for question/).first().fill('True')
  await page.getByRole('button', { name: 'Submit reading answers' }).click()
  await expect(page.getByText('Mock reading submitted')).toBeVisible({ timeout: 60_000 })
  await expect(page.getByText(/accuracy 100%/)).toBeVisible()
})
