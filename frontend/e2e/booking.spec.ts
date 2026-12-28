import { expect, test, type Browser, type Page } from '@playwright/test'

const PASSWORD = process.env.E2E_PASSWORD ?? 'demo-password-1'

/** Weekdays only, a different week per scenario and device, so tests never share a slot. */
function weekday(weeksAhead: number, project: string): string {
  const date = new Date()
  date.setUTCDate(date.getUTCDate() + weeksAhead * 7 + (project === 'phone' ? 35 : 0))
  while (date.getUTCDay() !== 3) date.setUTCDate(date.getUTCDate() + 1) // Wednesday
  return date.toISOString().slice(0, 10)
}

const clock = (iso: string, zone: string) =>
  new Intl.DateTimeFormat('en-GB', { timeZone: zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(
    new Date(iso),
  )

async function signIn(browser: Browser, who: string): Promise<Page> {
  const page = await (await browser.newContext()).newPage()
  await page.goto('/login')
  await page.getByLabel('Email').fill(`${who}@slotzero.demo`)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(/\/(patient|doctor)$/)
  return page
}

async function openDoctor(page: Page, name: string, date: string): Promise<string> {
  await page.goto('/patient/doctors')
  await page.getByRole('link', { name: `See times for ${name}` }).click()
  await expect(page.getByRole('heading', { level: 1, name })).toBeVisible()
  const path = new URL(page.url()).pathname
  await page.goto(`${path}?date=${date}`)
  await expect(page.locator('.slot').first()).toBeVisible()
  return path
}

async function book(page: Page): Promise<{ startAt: string; url: string }> {
  await page.locator('.slot').first().click()
  const response = page.waitForResponse((r) => r.url().endsWith('/api/v1/appointments') && r.request().method() === 'POST')
  await page.getByRole('button', { name: 'Confirm booking' }).click()
  const body = (await (await response).json()) as { start_at: string }
  await expect(page).toHaveURL(/\/patient\/appointments\/\d+$/)
  return { startAt: body.start_at, url: page.url() }
}

for (const { doctor, name, zone, city, week } of [
  { doctor: 'meera', name: 'Dr. Meera Sharma', zone: 'Europe/London', city: 'London', week: 1 },
  { doctor: 'alex', name: 'Dr. Alex Morgan', zone: 'America/New_York', city: 'New York', week: 1 },
]) {
  test(`Asha books ${name}; both see the same appointment in their own time`, async ({ browser }, info) => {
    const asha = await signIn(browser, 'asha')
    await openDoctor(asha, name, weekday(week, info.project.name))
    const { startAt } = await book(asha)
    await expect(asha.locator('.time-pair')).toContainText(clock(startAt, 'Asia/Kolkata'))
    await expect(asha.locator('.time-pair')).toContainText(`${clock(startAt, zone)} ${city}`)

    const doc = await signIn(browser, doctor)
    const row = doc.locator('.appointment-row', { hasText: 'Asha Verma' }).filter({ hasText: clock(startAt, zone) })
    await expect(row.first()).toContainText(`Patient in Kolkata: ${clock(startAt, 'Asia/Kolkata')}`)
  })
}

test('Asha and Sam race for one slot: one wins, the other is told', async ({ browser }, info) => {
  const date = weekday(2, info.project.name)
  const [asha, sam] = await Promise.all([signIn(browser, 'asha'), signIn(browser, 'sam')])
  await openDoctor(asha, 'Dr. Meera Sharma', date)
  await openDoctor(sam, 'Dr. Meera Sharma', date)
  // The last slot of London's day (16:30) falls on the same date for both patients.
  for (const page of [asha, sam]) {
    await page.locator('.slot', { hasText: '16:30 London' }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
  }
  await Promise.all([asha, sam].map((page) => page.getByRole('button', { name: 'Confirm booking' }).click()))

  const won = async (page: Page) => {
    const confirmed = page.getByText('Appointment confirmed.')
    const lost = page.getByText('Someone just booked that time. Here are the remaining slots.')
    await expect(confirmed.or(lost)).toBeVisible()
    return confirmed.isVisible()
  }
  const outcomes = await Promise.all([won(asha), won(sam)])
  expect(outcomes.filter(Boolean)).toHaveLength(1)
})

test('cancelling frees the slot, and nobody can open another patient’s appointment', async ({ browser }, info) => {
  const date = weekday(3, info.project.name)
  const [asha, sam] = await Promise.all([signIn(browser, 'asha'), signIn(browser, 'sam')])
  const doctorPath = await openDoctor(asha, 'Dr. Oliver Bennett', date)
  const slot = (page: Page) => page.locator('.slot', { hasText: '16:00 London' })
  await slot(asha).click()
  await asha.getByRole('button', { name: 'Confirm booking' }).click()
  await expect(asha).toHaveURL(/\/patient\/appointments\/\d+$/)
  const appointmentPath = new URL(asha.url()).pathname

  await sam.goto(appointmentPath)
  await expect(sam.getByText('Appointment not found.')).toBeVisible()
  await expect(sam.getByText('Asha')).toHaveCount(0)

  await sam.goto(`${doctorPath}?date=${date}`)
  await expect(sam.locator('.slot').first()).toBeVisible()
  await expect(slot(sam)).toHaveCount(0)

  await asha.getByRole('button', { name: 'Cancel appointment' }).click()
  await asha.getByRole('button', { name: 'Yes, cancel it' }).click()
  await expect(asha.getByText('Appointment cancelled. The time is available again.')).toBeVisible()
  await expect(slot(sam)).toHaveCount(1, { timeout: 10_000 }) // live refresh, no reload
})

test('Asha moves an appointment to another time', async ({ browser }, info) => {
  const asha = await signIn(browser, 'asha')
  await openDoctor(asha, 'Dr. Meera Sharma', weekday(4, info.project.name))
  const { startAt } = await book(asha)
  await asha.getByRole('link', { name: 'Reschedule' }).click()
  await asha.locator('.slot').nth(3).click()
  await asha.getByRole('button', { name: 'Move appointment' }).click()
  await expect(asha.getByText('Appointment moved.')).toBeVisible()
  await expect(asha.locator('.time-pair')).not.toContainText(clock(startAt, 'Asia/Kolkata'))
  await expect(asha.getByText(/Moved by Asha Verma/)).toBeVisible()
})
