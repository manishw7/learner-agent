import { test as base, expect } from '@playwright/test'

type ExtraFixtures = { consoleErrors: string[] }

/**
 * Fails any test that produced browser console errors, uncaught exceptions or
 * 5xx responses. Network aborts caused by the learner pressing Stop are not
 * errors and are not collected here.
 */
export const test = base.extend<ExtraFixtures>({
  consoleErrors: [
    async ({ page }, use) => {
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
