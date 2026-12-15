import { test as base, expect } from '@playwright/test'

type Options = { onboarding: boolean }
type ExtraFixtures = { consoleErrors: string[] }

/**
 * Fails any test that produced browser console errors, uncaught exceptions or
 * 5xx responses. The first-run welcome dialog is suppressed unless a test opts
 * in with `test.use({ onboarding: true })`.
 */
export const test = base.extend<Options & ExtraFixtures>({
  onboarding: [false, { option: true }],
  consoleErrors: [
    async ({ page, onboarding }, use) => {
      if (!onboarding) {
        await page.addInitScript(() => {
          try { localStorage.setItem('learner.onboarded', '1') } catch { /* about:blank */ }
        })
      }
      const errors: string[] = []
      page.on('console', (message) => {
        if (message.type() === 'error') errors.push(message.text())
      })
      page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))
      page.on('response', (response) => {
        if (response.status() >= 500) errors.push(`HTTP ${response.status()} ${response.url()}`)
      })
      await use(errors)
      expect(errors, 'browser console errors / 5xx responses').toEqual([])
    },
    { auto: true },
  ],
})

export { expect }
