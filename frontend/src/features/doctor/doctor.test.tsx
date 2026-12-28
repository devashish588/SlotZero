import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, meBody, renderApp } from '../../test/render'

const HOURS = [{ weekday: 0, start: '09:00', end: '12:00' }]
const APPOINTMENT = {
  id: 42,
  doctor: { id: 1, full_name: 'Dr. Meera Sharma', specialization: 'GP', timezone: 'Europe/London' },
  patient: { id: 2, full_name: 'Asha Verma', timezone: 'Asia/Kolkata' },
  start_at: '2027-01-12T10:00:00Z',
  end_at: '2027-01-12T10:30:00Z',
  status: 'confirmed',
  cancel_reason: null,
  created_at: '2027-01-11T08:00:00Z',
  can_change: true,
}
let calls: { method: string; path: string; body: unknown }[]
let replies: Record<string, () => Response>

beforeEach(() => {
  calls = []
  const me = meBody('doctor')
  me.user.timezone = 'Europe/London'
  replies = {
    'GET /auth/me': () => jsonResponse(200, me),
    'GET /doctor/settings': () =>
      jsonResponse(200, { timezone: 'Europe/London', consultation_minutes: 30, hours: HOURS }),
    'GET /doctor/blocks': () => jsonResponse(200, []),
    'GET /doctor/calendar': () =>
      jsonResponse(200, {
        timezone: 'Europe/London',
        hours: HOURS,
        appointments: [APPOINTMENT],
        blocks: [{ id: 5, start_at: '2027-01-13T09:00:00Z', end_at: '2027-01-14T12:00:00Z', label: 'Conference' }],
      }),
    'GET /appointments/42/history': () =>
      jsonResponse(200, [
        {
          action: 'booked',
          actor_name: 'Asha Verma',
          actor_role: 'patient',
          created_at: '2027-01-11T08:00:00Z',
          old_start_at: null,
          new_start_at: APPOINTMENT.start_at,
          reason: null,
        },
      ]),
  }
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2027-01-11T08:00:00Z') })
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      const path = new URL(url, 'http://x').pathname.replace('/api/v1', '')
      const method = init?.method ?? 'GET'
      calls.push({ method, path, body: init?.body ? JSON.parse(String(init.body)) : null })
      return Promise.resolve((replies[`${method} ${path}`] ?? (() => jsonResponse(404, {})))())
    }),
  )
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('SchedulePage', () => {
  it('adds a range and saves the whole week', async () => {
    replies['PUT /doctor/settings'] = () =>
      jsonResponse(200, { timezone: 'Europe/London', consultation_minutes: 60, hours: HOURS })
    const user = userEvent.setup()
    renderApp('/doctor/schedule')
    const tuesday = await screen.findByRole('group', { name: 'Tuesday' })
    expect(tuesday).toHaveTextContent('Closed')
    await user.click(within(tuesday).getByRole('button', { name: 'Add hours' }))
    await user.selectOptions(screen.getByLabelText('Appointment length'), '60')
    await user.click(screen.getByRole('button', { name: 'Save schedule' }))
    expect(await screen.findByText('Schedule saved.')).toBeInTheDocument()
    expect(calls.find((c) => c.method === 'PUT')?.body).toEqual({
      timezone: 'Europe/London',
      consultation_minutes: 60,
      hours: [...HOURS, { weekday: 1, start: '09:00', end: '17:00' }],
    })
  })

  it('blocks saving while a day is invalid and says why', async () => {
    const user = userEvent.setup()
    renderApp('/doctor/schedule')
    const monday = await screen.findByRole('group', { name: 'Monday' })
    const end = within(monday).getByLabelText('Monday range 1 end')
    await user.clear(end)
    expect(within(monday).getByText('Fill in both times.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Save schedule' })).toBeDisabled()
  })

  it('lists the bookings that stand in the way of a change', async () => {
    replies['PUT /doctor/settings'] = () =>
      jsonResponse(409, {
        error: {
          code: 'SCHEDULE_CONFLICT',
          message: 'Not saved: these bookings would fall outside your new hours.',
          conflicts: [
            { id: 42, patient_name: 'Asha Verma', start_at: APPOINTMENT.start_at, end_at: APPOINTMENT.end_at },
          ],
        },
      })
    const user = userEvent.setup()
    renderApp('/doctor/schedule')
    await user.click(await screen.findByRole('button', { name: 'Save schedule' }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Not saved')
    expect(within(alert).getByRole('link', { name: /Asha Verma/ })).toHaveTextContent('Tue 12 Jan, 10:00')
  })

  it('names clashes in the saved zone, matching the calendar, after a refused zone change', async () => {
    replies['PUT /doctor/settings'] = () =>
      jsonResponse(409, {
        error: {
          code: 'SCHEDULE_CONFLICT',
          message: 'Not saved.',
          conflicts: [
            { id: 42, patient_name: 'Asha Verma', start_at: '2027-01-18T02:00:00Z', end_at: '2027-01-18T02:30:00Z' },
          ],
        },
      })
    const user = userEvent.setup()
    renderApp('/doctor/schedule')
    await user.selectOptions(await screen.findByLabelText('Your time zone'), 'America/New_York')
    await user.click(screen.getByRole('button', { name: 'Save schedule' }))
    const link = await screen.findByRole('link', { name: /Asha Verma/ })
    expect(link).toHaveTextContent('Mon 18 Jan, 02:00 London')
    expect(link).toHaveAttribute('href', '/doctor/calendar?week=2027-01-18&open=42')
  })

  it('adds one hour after the last range, not the whole evening', async () => {
    const user = userEvent.setup()
    renderApp('/doctor/schedule')
    const monday = await screen.findByRole('group', { name: 'Monday' })
    await user.click(within(monday).getByRole('button', { name: 'Add hours' }))
    expect(within(monday).getByLabelText('Monday range 2 start')).toHaveValue('12:00')
    expect(within(monday).getByLabelText('Monday range 2 end')).toHaveValue('13:00')
  })
})

describe('CalendarPage', () => {
  it('places a booking by its local time', async () => {
    renderApp('/doctor/calendar')
    // Visible hours are 09:00-12:00 (three hours), so 10:00-10:30 starts a third of the way down.
    const booking = await screen.findByRole('button', { name: /10:00.*Asha Verma/ })
    expect(parseFloat(booking.style.top)).toBeCloseTo(100 / 3, 1)
    expect(parseFloat(booking.style.height)).toBeCloseTo(100 / 6, 1)
  })

  it('puts a booking on its day in the doctor zone and spreads a long block over its days', async () => {
    renderApp('/doctor/calendar')
    const tuesday = await screen.findByRole('group', { name: 'Tue 12 Jan 2027' })
    expect(within(tuesday).getByRole('button', { name: /10:00.*Asha Verma/ })).toBeInTheDocument()
    for (const name of ['Wed 13 Jan 2027', 'Thu 14 Jan 2027'])
      expect(within(screen.getByRole('group', { name })).getByText('Conference')).toBeInTheDocument()
    expect(within(tuesday).queryByText('Conference')).not.toBeInTheDocument()
  })

  it('needs a reason before cancelling, then sends it', async () => {
    replies['POST /doctor/appointments/42/cancel'] = () =>
      jsonResponse(200, { ...APPOINTMENT, status: 'cancelled' })
    const user = userEvent.setup()
    renderApp('/doctor/calendar')
    await user.click(await screen.findByRole('button', { name: /Asha Verma/ }))
    const dialog = await screen.findByRole('dialog')
    expect(dialog).toHaveTextContent("Patient's time: Tue 12 Jan, 15:30 Kolkata")
    expect(dialog).toHaveTextContent('30 minutes')
    expect(await within(dialog).findByText('Booked by Asha Verma')).toBeInTheDocument()
    await user.click(within(dialog).getByRole('button', { name: 'Cancel booking' }))
    const send = within(dialog).getByRole('button', { name: 'Cancel and tell the patient' })
    expect(send).toBeDisabled()
    await user.type(within(dialog).getByLabelText(/Reason/), 'Emergency')
    await user.click(send)
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(calls.find((c) => c.path.endsWith('/42/cancel'))?.body).toEqual({ reason: 'Emergency' })
  })
})
