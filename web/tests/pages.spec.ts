import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

const PAGES = [
  '/',
  '/runs',
  '/runs?agent=macro',
  '/runs/macro/AN-107/alone',
  '/runs/local/AN-101/alone',
  '/runs/local/AN-111/with',
  '/runs?agent=holo',
  '/runs/holo-notes/AN-109/alone',
  '/runs/holo-notes/AN-109/with',
  '/runs/holo/AN-102/alone',
  '/try',
  '/how',
  '/nowhere',
]

for (const path of PAGES) {
  for (const colorScheme of ['light', 'dark'] as const) {
    test(`${path} is accessible and fits, in ${colorScheme}`, async ({ page }) => {
      const problems: string[] = []
      page.on('console', (message) => message.type() === 'error' && problems.push(message.text()))
      page.on('pageerror', (error) => problems.push(error.message))
      await page.emulateMedia({ colorScheme, reducedMotion: 'reduce' })
      await page.goto(path)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await page.waitForLoadState('networkidle')
      const { violations } = await new AxeBuilder({ page }).analyze()
      expect(violations.map(({ id, nodes }) => `${id}: ${nodes[0]?.html}`)).toEqual([])
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
      ).toBeLessThanOrEqual(0)
      expect(problems).toEqual([])
    })
  }
}

test('a stroke on the first page opens its run', async ({ page }) => {
  await page.goto('/')
  const stroke = page.getByRole('link', { name: /Watch the run/ }).first()
  await stroke.focus()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/runs\/.+\/AN-\d+\/alone$/)
  await expect(page.getByRole('heading', { name: 'What the count found' })).toBeVisible()
})

test('a recorded run plays, and each step can be picked', async ({ page }) => {
  await page.goto('/runs/macro/AN-107/alone')
  await page.getByRole('button', { name: 'Play' }).click()
  await expect(page.getByText(/^2 of/)).toBeVisible()
  await page.getByRole('button', { name: 'Pause' }).click()
  await page.getByRole('list', { name: 'Steps' }).getByRole('button', { name: /^Says/ }).first().click()
  await expect(page.getByRole('slider', { name: 'Step' })).toHaveAttribute('aria-valuetext', /DONE/)
})
