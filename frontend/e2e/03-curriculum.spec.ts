import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('diagnostic → personalised roadmap → lesson', async ({ page, request }) => {
  test.setTimeout(120_000)
  const project = await createProject(request, 'Curriculum journey')
  await page.goto(`/projects/${project.id}/curriculum`)

  await page.getByRole('button', { name: 'Run diagnostic', exact: true }).click()
  await expect(page.getByText('Stub diagnostic question 1 about German cases?')).toBeVisible()

  for (let index = 0; index < 3; index += 1) {
    const answer = page.getByPlaceholder('Reason it out here…')
    await expect(answer).toBeVisible()
    await answer.fill(`Attempt ${index + 1}: I think the conjugated verb is in second position.`)
    await page.getByRole('button', { name: 'Submit answer' }).click()
    await expect(page.getByRole('button', { name: /Next question|Finish diagnostic/ })).toBeVisible()
    if (index < 2) await page.getByRole('button', { name: /Next question/ }).click()
  }

  await page.getByRole('button', { name: 'Finish diagnostic' }).click()
  await expect(page.getByText(/DIAGNOSTIC COMPLETE/i)).toBeVisible()
  await expect(page.getByText('Stub diagnostic summary: solid basics, with gaps in German case endings.').first()).toBeVisible()

  await page.getByRole('button', { name: 'Generate a roadmap from this diagnostic' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Generate' }).click()
  await page.getByRole('tab', { name: /Roadmap/ }).click()
  await expect(page.getByText('Stub Module 1: Foundations').first()).toBeVisible({ timeout: 60_000 })
  await expect(page.getByText('Stub Module 2: Practice').first()).toBeVisible()

  await page.getByRole('button', { name: /core lesson/ }).first().click()
  const lessonDialog = page.getByRole('dialog')
  await expect(lessonDialog.getByText("This lesson hasn't been written yet")).toBeVisible()
  await lessonDialog.getByRole('button', { name: 'Write this lesson' }).first().click()
  await expect(lessonDialog.getByRole('heading', { name: 'Stub lesson' })).toBeVisible({ timeout: 30_000 })
  await expect(lessonDialog.getByText(/deterministic test stub/)).toBeVisible()
})
