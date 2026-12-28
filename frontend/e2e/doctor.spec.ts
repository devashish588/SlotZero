import { readFile } from 'node:fs/promises'
import { expect, test } from '@playwright/test'
import { signIn, weekday } from './helpers.ts'

// Each device edits its own doctor, so changing hours can't disturb another test. Both are in
// Asha's zone: her Wednesday would start on a New York doctor's Tuesday.
const DOCTORS = {
  desktop: { key: 'arjun', name: 'Dr. Arjun Mehta' },
  phone: { key: 'priya', name: 'Dr. Priya Nair' },
}

test('a doctor’s hours, time off and cancellations reach the patient', async ({ browser }, info) => {
  const { key, name } = DOCTORS[info.project.name as keyof typeof DOCTORS]
  const date = weekday(1, info.project.name)
  const [doctor, asha] = await Promise.all([signIn(browser, key), signIn(browser, 'asha')])

  // Asha books a Wednesday.
  await asha.goto('/patient/doctors')
  await asha.getByRole('link', { name: `See times for ${name}` }).click()
  await expect(asha.getByRole('heading', { level: 1, name })).toBeVisible()
  const doctorUrl = `${new URL(asha.url()).pathname}?date=${date}`
  await asha.goto(doctorUrl)
  await asha.locator('.slot').first().click()
  await asha.getByRole('button', { name: 'Confirm booking' }).click()
  await expect(asha).toHaveURL(/\/patient\/appointments\/\d+$/)

  // The appointment downloads as a calendar file.
  const download = asha.waitForEvent('download')
  await asha.getByRole('link', { name: 'Add to calendar' }).click()
  const file = await readFile(await (await download).path(), 'utf8')
  expect(file).toContain(`SUMMARY:Appointment with ${name}`)

  // Closing Wednesdays is refused, and the booking is named.
  await doctor.goto('/doctor/schedule')
  const wednesday = doctor.getByRole('group', { name: 'Wednesday' })
  await wednesday.getByRole('button', { name: 'Remove Wednesday range 1' }).click()
  await wednesday.getByRole('button', { name: 'Remove Wednesday range 1' }).click()
  await expect(wednesday).toContainText('Closed')
  await doctor.getByRole('button', { name: 'Save schedule' }).click()
  const alert = doctor.getByRole('alert')
  await expect(alert).toContainText('Not saved')

  // Follow the link to the booking and cancel it with a reason.
  await alert.getByRole('link', { name: /Asha Verma/ }).click()
  const dialog = doctor.getByRole('dialog')
  await expect(dialog).toContainText('Asha Verma')
  await dialog.getByRole('button', { name: 'Cancel booking' }).click()
  await dialog.getByLabel(/Reason/).fill('Clinic closed on Wednesdays')
  await dialog.getByRole('button', { name: 'Cancel and tell the patient' }).click()
  await expect(doctor.getByText('Booking cancelled.')).toBeVisible()

  // The patient sees why.
  await asha.reload()
  await expect(asha.getByText('Reason: Clinic closed on Wednesdays').first()).toBeVisible()

  await asha.goto('/patient')
  await asha.getByRole('button', { name: /^Notifications/ }).click()
  await expect(asha.getByRole('region', { name: 'Notifications' })).toContainText(`${name} cancelled your appointment`)

  // Now the change saves, and the patient sees no Wednesday times.
  await doctor.goto('/doctor/schedule')
  await wednesday.getByRole('button', { name: 'Remove Wednesday range 1' }).click()
  await wednesday.getByRole('button', { name: 'Remove Wednesday range 1' }).click()
  await doctor.getByRole('button', { name: 'Save schedule' }).click()
  await expect(doctor.getByText('Schedule saved.')).toBeVisible()
  await asha.goto(doctorUrl)
  await expect(asha.getByText('No open times on this date')).toBeVisible()

  // Time off can be added and removed.
  const thursday = new Date(`${date}T00:00:00Z`)
  thursday.setUTCDate(thursday.getUTCDate() + 1)
  const day = thursday.toISOString().slice(0, 10)
  await doctor.getByLabel('From').fill(`${day}T00:00`)
  await doctor.getByLabel('Until').fill(`${day}T23:00`)
  await doctor.getByLabel('Label (optional)').fill('Conference')
  await doctor.getByRole('button', { name: 'Block time' }).click()
  await expect(doctor.getByText('Time blocked.')).toBeVisible()
  await doctor.getByRole('button', { name: 'Remove Conference' }).click()
  await expect(doctor.getByText('No upcoming time off.')).toBeVisible()
})
