import { expect, test } from './fixtures'
import { baseURL } from './env'

test('first launch shows the dashboard shell', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText(/Good (morning|afternoon|evening)/)
  await expect(page.getByText('Local model').first()).toBeVisible()
  await expect(page.getByRole('link', { name: 'Dashboard' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'My projects' })).toBeVisible()
})

test('command palette opens with the keyboard and navigates', async ({ page }) => {
  await page.goto('/')
  await page.keyboard.press('Meta+k')
  const dialog = page.getByRole('dialog', { name: 'Command palette' })
  await expect(dialog).toBeVisible()
  await dialog.getByRole('button', { name: /My learning projects/ }).click()
  await expect(page).toHaveURL(/\/projects$/)
})

test('theme toggle persists across reload', async ({ page }) => {
  await page.goto('/')
  const html = page.locator('html')
  await expect(html).toHaveAttribute('data-theme', 'dark')
  await page.getByRole('button', { name: 'Toggle theme' }).click()
  await expect(html).toHaveAttribute('data-theme', 'light')
  await page.reload()
  await expect(html).toHaveAttribute('data-theme', 'light')
})

test('no external network requests are made', async ({ page }) => {
  const urls: string[] = []
  page.on('request', (request) => urls.push(request.url()))
  await page.goto('/')
  await page.getByRole('link', { name: 'Settings' }).click()
  await expect(page.getByText('Privacy & data')).toBeVisible()
  const external = urls.filter(
    (url) => !url.startsWith(baseURL) && !url.startsWith('data:') && !url.startsWith('blob:'),
  )
  expect(external, 'requests must stay on the local origin').toEqual([])
})

test('dialogs trap focus and restore it on close', async ({ page }) => {
  await page.goto('/projects')
  const trigger = page.getByRole('button', { name: 'New project' }).first()
  await trigger.click()
  const dialog = page.getByRole('dialog', { name: 'New learning project' })
  await expect(dialog).toBeVisible()
  for (let index = 0; index < 14; index += 1) {
    await page.keyboard.press('Tab')
    const inside = await dialog.evaluate((node) => node.contains(document.activeElement))
    expect(inside, `focus escaped after ${index + 1} tabs`).toBe(true)
  }
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(trigger).toBeFocused()
})

test.describe('responsive layout', () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test('mobile drawer navigation works', async ({ page }) => {
    await page.goto('/')
    await page.getByRole('button', { name: 'Open menu' }).click()
    await page.getByRole('link', { name: 'My projects' }).click()
    await expect(page).toHaveURL(/\/projects$/)
    await expect(page.getByRole('heading', { level: 1 })).toContainText("Everything you're learning")
  })
})
