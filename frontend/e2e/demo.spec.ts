import { expect, test } from '@playwright/test'

test('a visitor tries the demo, wins no double-booking, and sees both sides', async ({ page, browser }, info) => {
  await page.goto('/login')
  await page.getByRole('button', { name: /Asha Verma/ }).click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Asha')

  await page.goto('/patient/doctors')
  await page.getByRole('link', { name: 'See times for Dr. Meera Sharma' }).click()
  await page.getByRole('button', { name: 'Start the race' }).click()
  await expect(page.getByRole('status', { name: 'Race result' })).toContainText('1 booked, 19 refused')
  if (process.env.SHOTS) {
    await page.waitForTimeout(1100)
    await page.screenshot({ path: `${process.env.SHOTS}/${info.project.name}-race.png`, fullPage: true })
  }

  // The winner is a real booking on the doctor's side of the same private copy.
  if (info.project.name === 'phone') await page.getByRole('button', { name: 'Open menu' }).click()
  await page.getByLabel('Viewing the demo as').selectOption('meera')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Dr. Sharma')
  await expect(page.locator('.appointment-row')).toHaveCount(1)
  await expect(page.locator('.appointment-row')).toContainText('Race bot')

  // Another visitor starts clean.
  const other = await (await browser.newContext()).newPage()
  await other.goto('/login')
  if (process.env.SHOTS) await other.screenshot({ path: `${process.env.SHOTS}/${info.project.name}-login.png` })
  await other.getByRole('button', { name: /Dr. Meera Sharma/ }).click()
  await expect(other.getByText('Nothing left today')).toBeVisible()
  await expect(other.locator('.appointment-row')).toHaveCount(0)
})
