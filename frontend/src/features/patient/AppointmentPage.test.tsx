import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, meBody, renderApp } from '../../test/render'

const BASE = {
  id: 42,
  doctor: { id: 7, full_name: 'Dr. Meera Sharma', specialization: 'General Practitioner', timezone: 'Europe/London' },
  patient: { id: 1, full_name: 'Asha Verma', timezone: 'Asia/Kolkata' },
  start_at: '2027-01-18T10:00:00Z',
  end_at: '2027-01-18T10:30:00Z',
  status: 'confirmed',
  cancel_reason: null,
  created_at: '2027-01-11T08:00:00Z',
  can_change: true,
}
const HISTORY = [
  {
    action: 'booked',
    actor_name: 'Asha Verma',
    actor_role: 'patient',
    created_at: '2027-01-11T08:00:00Z',
    old_start_at: null,
    new_start_at: '2027-01-18T10:00:00Z',
    reason: null,
  },
]
const failure = (status: number, code: string, message: string) => () =>
  jsonResponse(status, { error: { code, message } })

let appointment: typeof BASE
let role: 'patient' | 'doctor'
let onCancel: () => Response
let onReschedule: () => Response
let getAppointment: () => Response

beforeEach(() => {
  appointment = { ...BASE }
  role = 'patient'
  onCancel = () => {
    appointment = { ...appointment, status: 'cancelled', can_change: false }
    return jsonResponse(200, appointment)
  }
  onReschedule = () => {
    appointment = { ...appointment, start_at: '2027-01-18T11:00:00Z', end_at: '2027-01-18T11:30:00Z' }
    return jsonResponse(200, appointment)
  }
  getAppointment = () => jsonResponse(200, appointment)
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2027-01-11T08:00:00Z') })
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      const reply = () => {
        if (url.endsWith('/auth/me')) return jsonResponse(200, meBody(role))
        if (url.endsWith('/42/cancel')) return onCancel()
        if (url.endsWith('/42/reschedule')) return onReschedule()
        if (url.endsWith('/42/history')) return jsonResponse(200, HISTORY)
        if (url.endsWith('/appointments/42')) return getAppointment()
        if (url.includes('/appointments?when=upcoming')) return jsonResponse(200, [appointment])
        if (url.includes('/appointments?when=past')) return jsonResponse(200, [])
        if (url.includes('/slots'))
          return jsonResponse(200, {
            date: '2027-01-18',
            doctor_timezone: 'Europe/London',
            slots: [{ start_at: '2027-01-18T11:00:00Z', end_at: '2027-01-18T11:30:00Z' }],
          })
        return jsonResponse(404, {})
      }
      return Promise.resolve(reply())
    }),
  )
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('AppointmentPage', () => {
  it('shows both time zones and the history', async () => {
    renderApp('/patient/appointments/42')
    expect(await screen.findByText('Mon 18 Jan, 15:30')).toBeInTheDocument()
    expect(screen.getByText(/Doctor's time: Mon 18 Jan, 10:00 London/)).toBeInTheDocument()
    expect(await screen.findByText(/Booked by Asha Verma/)).toBeInTheDocument()
    expect(screen.getByText(/30 minutes/)).toBeInTheDocument()
  })

  it('asks before cancelling, then confirms it', async () => {
    const user = userEvent.setup()
    renderApp('/patient/appointments/42')
    await user.click(await screen.findByRole('button', { name: 'Cancel appointment' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Yes, cancel it' }))
    expect(await screen.findByText('Appointment cancelled. The time is available again.')).toBeInTheDocument()
    expect(await screen.findByText('Cancelled')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cancel appointment' })).not.toBeInTheDocument()
  })

  it('shows the policy message when it is too late', async () => {
    const message = 'Appointments can be cancelled up to 2 hours before they start.'
    onCancel = failure(409, 'CANCEL_WINDOW_CLOSED', message)
    const user = userEvent.setup()
    renderApp('/patient/appointments/42')
    await user.click(await screen.findByRole('button', { name: 'Cancel appointment' }))
    await user.click(await screen.findByRole('button', { name: 'Yes, cancel it' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(message)
  })

  it('hides the actions inside the 2-hour window and explains why', async () => {
    appointment = { ...BASE, can_change: false }
    renderApp('/patient/appointments/42')
    expect(await screen.findByText(/can't be changed online less than 2 hours/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Reschedule' })).not.toBeInTheDocument()
  })

  it('says not found for someone else’s appointment', async () => {
    getAppointment = failure(404, 'NOT_FOUND', 'Appointment not found.')
    renderApp('/patient/appointments/42')
    expect(await screen.findByText('Appointment not found.')).toBeInTheDocument()
  })
})

describe('ReschedulePage', () => {
  async function pickNewTime() {
    const user = userEvent.setup()
    const { router } = renderApp('/patient/appointments/42/reschedule')
    await user.click(await screen.findByRole('button', { name: /16:30/ }))
    await user.click(await screen.findByRole('button', { name: 'Move appointment' }))
    return router
  }

  it('moves the appointment and returns to it', async () => {
    const router = await pickNewTime()
    await waitFor(() => expect(router.state.location.pathname).toBe('/patient/appointments/42'))
    expect(await screen.findByText('Appointment moved.')).toBeInTheDocument()
    expect(await screen.findByText('Mon 18 Jan, 16:30')).toBeInTheDocument()
  })

  it('keeps the original when the new time was just taken', async () => {
    onReschedule = failure(409, 'SLOT_TAKEN', 'taken')
    const router = await pickNewTime()
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'That time was just taken. Your original appointment is unchanged.',
    )
    expect(router.state.location.pathname).toBe('/patient/appointments/42/reschedule')
  })
})

describe('lists', () => {
  it('shows a patient their upcoming appointments', async () => {
    renderApp('/patient/appointments')
    expect(await screen.findByRole('link', { name: /Dr. Meera Sharma/ })).toHaveTextContent('Mon 18 Jan, 15:30')
  })

  it('shows a doctor the booking in the doctor zone with the patient zone labelled', async () => {
    role = 'doctor'
    const london = meBody('doctor')
    london.user.timezone = 'Europe/London'
    const original = globalThis.fetch
    vi.stubGlobal('fetch', (url: string) =>
      url.endsWith('/auth/me') ? Promise.resolve(jsonResponse(200, london)) : original(url),
    )
    renderApp('/doctor')
    const item = (await screen.findByText('Asha Verma')).closest('li')
    expect(item).toHaveTextContent('Mon 18 Jan, 10:00')
    expect(item).toHaveTextContent('Patient in Kolkata: 15:30')
  })
})
