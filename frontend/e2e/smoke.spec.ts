import { expect, test } from '@playwright/test'

const PASSWORD = process.env.E2E_PASSWORD ?? 'demo-password-1'

test('a seeded patient signs in, sees their home page, and signs out', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByText(/Demo: fictional data only/)).toBeVisible()

  await page.getByLabel('Email').fill('asha@slotzero.demo')
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()

  await expect(page).toHaveURL(/\/patient$/)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Asha')
  await expect(page.getByLabel('Your time zone')).toBeVisible()
  await expect(page.getByLabel('Your time zone')).toHaveValue('Asia/Kolkata')

  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login$/)
})

test('wrong password shows a plain message', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill('sam@slotzero.demo')
  await page.getByLabel('Password').fill('definitely-wrong')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toHaveText(/Email or password is incorrect/)
})
