import { expect, type Browser, type BrowserContextOptions, type Page } from '@playwright/test'

export const PASSWORD = process.env.E2E_PASSWORD ?? 'demo-password-1'

type State = BrowserContextOptions['storageState']
const sessions = new Map<string, State>()

/** Sign in once per user and worker, then reuse the session (the login endpoint is rate limited). */
export async function signIn(browser: Browser, who: string): Promise<Page> {
  const known = sessions.get(who)
  const context = await browser.newContext(known ? { storageState: known } : {})
  const page = await context.newPage()
  if (known) {
    await page.goto('/')
  } else {
    await page.goto('/login')
    await page.getByLabel('Email').fill(`${who}@slotzero.demo`)
    await page.getByLabel('Password').fill(PASSWORD)
    await page.getByRole('button', { name: 'Sign in' }).click()
  }
  await expect(page).toHaveURL(/\/(patient|doctor)$/)
  if (!known) sessions.set(who, await context.storageState())
  return page
}

/** A Wednesday some weeks ahead; phone and desktop use different weeks, so they never share a slot. */
export function weekday(weeksAhead: number, project: string): string {
  const date = new Date()
  date.setUTCDate(date.getUTCDate() + weeksAhead * 7 + (project === 'phone' ? 35 : 0))
  while (date.getUTCDay() !== 3) date.setUTCDate(date.getUTCDate() + 1)
  return date.toISOString().slice(0, 10)
}
