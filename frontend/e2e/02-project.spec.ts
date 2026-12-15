import { createProject } from './helpers'
import { expect, test } from './fixtures'

test('create a project through the guided dialog and open its workspace', async ({ page }) => {
  await page.goto('/projects?new=1')
  const dialog = page.getByRole('dialog', { name: 'New learning project' })
  await expect(dialog).toBeVisible()
  await dialog.locator('#project-name').fill('German conversation')
  await dialog.locator('#objective').fill('Hold a 20-minute conversation in German')
  await dialog.locator('#start').fill('A0')
  await dialog.locator('#target').fill('B2')
  await dialog.locator('#deadline').fill('2027-06-01')
  await dialog.locator('#weekly').fill('300')
  await expect(dialog.getByText(/hours available before the deadline/)).toBeVisible()
  await dialog.getByRole('button', { name: 'Create project' }).click()
  await expect(page).toHaveURL(/\/projects\/\d+/)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('German conversation')
  await expect(page.getByText(/learning contract/i)).toBeVisible()
  await expect(page.getByText(/German conversation/).first()).toBeVisible()
})

test('project switcher lists projects and can jump between them', async ({ page, request }) => {
  const first = await createProject(request, 'Switcher A')
  const second = await createProject(request, 'Switcher B')
  await page.goto(`/projects/${first.id}`)
  await page.locator('aside button').filter({ hasText: first.name }).first().click()
  await expect(page.getByRole('listbox', { name: 'Switch project' })).toBeVisible()
  await page.getByRole('option', { name: new RegExp(second.name.split(' ').slice(0, 2).join(' ')) }).first().click()
  await expect(page).toHaveURL(new RegExp(`/projects/${second.id}$`))
})

test('the switcher offers the full project list', async ({ page }) => {
  await page.goto('/')
  await page.locator('aside button').filter({ hasText: /Choose a project|German|Switcher/ }).first().click()
  await page.getByRole('button', { name: /All projects & creation/ }).click()
  await expect(page).toHaveURL(/\/projects$/)
})
