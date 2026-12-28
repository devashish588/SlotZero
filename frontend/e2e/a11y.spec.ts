import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

async function check(page: Page, name: string) {
  const { violations } = await new AxeBuilder({ page }).analyze()
  const serious = violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')
  expect.soft(
    serious.map((v) => `${name}: ${v.id} at ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`),
  ).toEqual([])
}

test('main pages have no serious accessibility problems', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Try the demo' })).toBeVisible()
  await check(page, 'login')
  await page.goto('/register')
  await expect(page.getByRole('heading', { name: 'Create your account' })).toBeVisible()
  await check(page, 'register')

  await page.goto('/login')
  await page.getByRole('button', { name: /Asha Verma/ }).click()
  await expect(page.getByText('No upcoming appointments')).toBeVisible()
  await page.goto('/patient/doctors')
  await page.getByRole('link', { name: 'See times for Dr. Meera Sharma' }).click()
  await page.getByRole('button', { name: 'Next day →' }).click()
  await page.getByRole('button', { name: 'Start the race' }).click()
  await expect(page.getByRole('status', { name: 'Race result' })).toBeVisible()
  await check(page, 'booking')
  while (!(await page.locator('.slot').count())) {
    await page.getByRole('button', { name: 'Next day →' }).click()
    await page.waitForLoadState('networkidle')
  }
  await page.locator('.slot').first().click()
  await check(page, 'confirm dialog')
  await page.getByRole('button', { name: 'Confirm booking' }).click()
  await expect(page.getByRole('heading', { name: 'History' })).toBeVisible()
  await check(page, 'appointment')
  await page.goto('/patient')
  await expect(page.getByRole('region', { name: 'Next appointment' })).toBeVisible()
  await check(page, 'patient home')

  await page.request.post('/api/v1/demo/sessions', { data: { persona: 'meera' } })
  for (const [path, heading] of [
    ['/doctor', /Good day/],
    ['/doctor/calendar', 'Calendar'],
    ['/doctor/schedule', 'Weekly hours'],
  ] as const) {
    await page.goto(path)
    await expect(page.getByRole('heading', { name: heading })).toBeVisible()
    await page.waitForLoadState('networkidle')
    await check(page, path)
  }
})
