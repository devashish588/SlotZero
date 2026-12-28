import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, meBody, renderApp } from '../../test/render'

const DOCTOR = {
  id: 7,
  full_name: 'Dr. Meera Sharma',
  specialization: 'General Practitioner',
  bio: 'Everyday health.',
  timezone: 'Europe/London',
  consultation_minutes: 30,
  next_available: null,
  available_count: null,
}
const SLOT_A = { start_at: '2027-01-18T10:00:00Z', end_at: '2027-01-18T10:30:00Z' }
const SLOT_B = { start_at: '2027-01-18T10:30:00Z', end_at: '2027-01-18T11:00:00Z' }
const APPOINTMENT = {
  id: 42,
  doctor: { id: 7, full_name: DOCTOR.full_name, specialization: DOCTOR.specialization, timezone: DOCTOR.timezone },
  patient: { id: 1, full_name: 'Asha Verma', timezone: 'Asia/Kolkata' },
  ...SLOT_A,
  status: 'confirmed',
  cancel_reason: null,
  created_at: '2027-01-11T08:00:00Z',
  can_change: true,
}

let slots = [SLOT_A, SLOT_B]
let bookResponses: (() => Promise<Response>)[] = []
let bookBodies: { doctor_id: number; start_at: string; idempotency_key: string }[] = []

beforeEach(() => {
  slots = [SLOT_A, SLOT_B]
  bookResponses = []
  bookBodies = []
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2027-01-11T08:00:00Z') })
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/auth/me')) return Promise.resolve(jsonResponse(200, meBody('patient')))
      if (url.includes('/slots')) {
        const date = new URL(url, 'http://x').searchParams.get('date')
        return Promise.resolve(jsonResponse(200, { date, doctor_timezone: 'Europe/London', slots }))
      }
      if (url.endsWith('/doctors/7')) return Promise.resolve(jsonResponse(200, DOCTOR))
      if (url.endsWith('/appointments') && init?.method === 'POST') {
        bookBodies.push(JSON.parse(String(init.body)))
        return (bookResponses.shift() ?? (() => Promise.resolve(jsonResponse(201, APPOINTMENT))))()
      }
      if (url.endsWith('/appointments/42')) return Promise.resolve(jsonResponse(200, APPOINTMENT))
      if (url.endsWith('/history')) return Promise.resolve(jsonResponse(200, []))
      return Promise.resolve(jsonResponse(404, {}))
    }),
  )
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

async function openConfirm() {
  const user = userEvent.setup()
  await user.click(await screen.findByRole('button', { name: /15:30/ }))
  return { user, dialog: await screen.findByRole('dialog') }
}

describe('DoctorBookingPage', () => {
  it('lists slots in the patient time with the doctor time beside it', async () => {
    renderApp('/patient/doctors/7?date=2027-01-18')
    const slot = await screen.findByRole('button', { name: /15:30/ })
    expect(slot).toHaveTextContent('10:00 London')
  })

  it('confirms in both zones, books once and opens the appointment', async () => {
    const { router } = renderApp('/patient/doctors/7?date=2027-01-18')
    const { user, dialog } = await openConfirm()
    expect(dialog).toHaveTextContent('Mon 18 Jan, 15:30')
    expect(dialog).toHaveTextContent('Mon 18 Jan, 10:00')
    await user.click(within(dialog).getByRole('button', { name: 'Confirm booking' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/patient/appointments/42'))
    expect(bookBodies).toHaveLength(1)
    expect(bookBodies[0]).toMatchObject({ doctor_id: 7, start_at: SLOT_A.start_at })
  })

  it('reuses the same idempotency key when a failed request is retried', async () => {
    bookResponses = [() => Promise.reject(new TypeError('offline'))]
    renderApp('/patient/doctors/7?date=2027-01-18')
    const { user, dialog } = await openConfirm()
    await user.click(within(dialog).getByRole('button', { name: 'Confirm booking' }))
    expect(await within(dialog).findByRole('alert')).toHaveTextContent("Can't reach SlotZero")
    await user.click(within(dialog).getByRole('button', { name: 'Confirm booking' }))
    await waitFor(() => expect(bookBodies).toHaveLength(2))
    expect(bookBodies[1]?.idempotency_key).toBe(bookBodies[0]?.idempotency_key)
  })

  it('says so when someone else takes the slot, and refreshes the list', async () => {
    bookResponses = [
      () => Promise.resolve(jsonResponse(409, { error: { code: 'SLOT_TAKEN', message: 'taken' } })),
    ]
    renderApp('/patient/doctors/7?date=2027-01-18')
    const { user, dialog } = await openConfirm()
    slots = [SLOT_B]
    await user.click(within(dialog).getByRole('button', { name: 'Confirm booking' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Someone just booked that time. Here are the remaining slots.',
    )
    await waitFor(() => expect(screen.queryByRole('button', { name: /15:30/ })).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: /16:00/ })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('explains an empty day and a past day', async () => {
    slots = []
    renderApp('/patient/doctors/7?date=2027-01-17')
    expect(await screen.findByText('No open times on this date')).toBeInTheDocument()
    renderApp('/patient/doctors/7?date=2027-01-04')
    expect(await screen.findByText('This date is in the past')).toBeInTheDocument()
  })
})
