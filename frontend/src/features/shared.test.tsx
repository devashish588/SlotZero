import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, meBody, renderApp } from '../test/render'

const APPOINTMENT = {
  id: 42,
  doctor: { id: 7, full_name: 'Dr. Meera Sharma', specialization: 'GP', timezone: 'Europe/London' },
  patient: { id: 1, full_name: 'Asha Verma', timezone: 'Asia/Kolkata' },
  start_at: '2027-03-29T09:00:00Z',
  end_at: '2027-03-29T09:30:00Z',
  status: 'confirmed',
  cancel_reason: null,
  created_at: '2027-03-01T08:00:00Z',
  can_change: true,
}
const NOTIFICATION = {
  id: 9,
  appointment_id: 42,
  action: 'rescheduled',
  actor_name: 'Dr. Meera Sharma',
  old_start_at: '2027-03-29T09:00:00Z',
  new_start_at: '2027-03-29T10:00:00Z',
  reason: 'Clinic moved',
  created_at: '2027-03-27T08:00:00Z',
  read: false,
}
const CHANGE = { at: '2027-03-28T01:00:00Z', date: '2027-03-28', local_before: '01:00', local_after: '02:00' }
let inbox: { unread: number; items: (typeof NOTIFICATION)[] }
let upcoming: (typeof APPOINTMENT)[]
let marked: unknown[]

beforeEach(() => {
  inbox = { unread: 1, items: [NOTIFICATION] }
  upcoming = [APPOINTMENT]
  marked = []
  vi.useFakeTimers({ toFake: ['Date'], now: new Date('2027-03-27T08:00:00Z') })
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      const reply = () => {
        const u = new URL(url, 'http://x')
        if (url.endsWith('/auth/me')) return jsonResponse(200, meBody('patient'))
        if (url.endsWith('/notifications/read')) {
          marked.push(JSON.parse(String(init?.body)))
          inbox = { unread: 0, items: [{ ...NOTIFICATION, read: true }] }
          return new Response(null, { status: 204 })
        }
        if (url.endsWith('/notifications')) return jsonResponse(200, inbox)
        if (u.pathname.endsWith('/time/transitions'))
          return jsonResponse(200, u.searchParams.get('zone') === 'Europe/London' ? [CHANGE] : [])
        if (url.includes('when=upcoming')) return jsonResponse(200, upcoming)
        if (url.endsWith('/doctors/7'))
          return jsonResponse(200, {
            id: 7, full_name: 'Dr. Meera Sharma', specialization: 'GP', bio: '', timezone: 'Europe/London',
            consultation_minutes: 30, next_available: null, available_count: null,
          })
        if (url.includes('/slots'))
          return jsonResponse(200, { date: '2027-03-28', doctor_timezone: 'Europe/London', slots: [] })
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

describe('next appointment card', () => {
  it('shows a countdown and the instant in all three zones, mine first', async () => {
    renderApp('/patient')
    const card = await screen.findByRole('region', { name: 'Next appointment' })
    expect(card).toHaveTextContent('in 2 days, 1 h')
    const zones = within(card).getAllByRole('listitem').map((li) => li.textContent)
    expect(zones).toEqual([
      expect.stringMatching(/14:30.*Kolkata.*You/),
      expect.stringMatching(/10:00.*London.*Your doctor/),
      expect.stringMatching(/05:00.*New York/),
    ])
    expect(within(card).getByRole('link', { name: 'Add to calendar' })).toHaveAttribute(
      'href',
      '/api/v1/appointments/42/calendar.ics',
    )
  })

  it('warns that clocks change before the appointment', async () => {
    renderApp('/patient')
    expect(
      await screen.findByText(/Clocks go forward in London on Sun 28 Mar, before this appointment/),
    ).toBeInTheDocument()
  })

  it('points to finding a doctor when there is nothing booked', async () => {
    upcoming = []
    renderApp('/patient')
    expect(await screen.findByText('No upcoming appointments')).toBeInTheDocument()
  })
})

it('explains a clock change on the chosen booking date', async () => {
  renderApp('/patient/doctors/7?date=2027-03-28')
  expect(
    await screen.findByText(/Clocks go forward in London on Sun 28 Mar: 01:00 to 01:59 doesn't exist/),
  ).toBeInTheDocument()
})

describe('notification bell', () => {
  it('shows what changed in my zone, marks it read and opens the appointment', async () => {
    const user = userEvent.setup()
    const { router } = renderApp('/patient')
    await user.click(await screen.findByRole('button', { name: 'Notifications, 1 unread' }))
    const panel = await screen.findByRole('region', { name: 'Notifications' })
    expect(panel).toHaveTextContent('Dr. Meera Sharma moved your appointment to Mon 29 Mar, 15:30')
    expect(panel).toHaveTextContent('Clinic moved')
    await user.click(within(panel).getByRole('link', { name: /moved your appointment/ }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/patient/appointments/42'))
    expect(marked).toEqual([{ ids: [9] }])
    expect(await screen.findByRole('button', { name: 'Notifications' })).toBeInTheDocument()
  })

  it('closes with Escape and returns focus to the bell', async () => {
    const user = userEvent.setup()
    renderApp('/patient')
    const bell = await screen.findByRole('button', { name: 'Notifications, 1 unread' })
    await user.click(bell)
    await screen.findByRole('region', { name: 'Notifications' })
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('region', { name: 'Notifications' })).not.toBeInTheDocument()
    expect(bell).toHaveFocus()
  })
})
