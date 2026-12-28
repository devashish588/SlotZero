import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { jsonResponse, meBody, renderApp } from '../../test/render'

const signedOut = () => jsonResponse(401, { error: { code: 'UNAUTHENTICATED', message: 'Please sign in.' } })
const demo = (role: 'patient' | 'doctor') => {
  const me = meBody(role)
  me.user.is_demo = true
  return me
}
let me: () => Response
let raceReply: () => Response
let personas: string[]

beforeEach(() => {
  me = signedOut
  personas = []
  raceReply = () =>
    jsonResponse(200, {
      doctor_name: 'Dr. Meera Sharma',
      start_at: '2027-01-12T10:00:00Z',
      attempts: Array.from({ length: 20 }, (_, i) => ({
        name: `Race bot ${i + 1}`,
        outcome: i === 6 ? 'confirmed' : 'SLOT_TAKEN',
        ms: 10 + i,
      })),
      confirmed: 1,
      refused: 19,
    })
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      const reply = () => {
        if (url.endsWith('/demo/sessions')) {
          const { persona } = JSON.parse(String(init?.body)) as { persona: string }
          personas.push(persona)
          const role = ['meera', 'alex'].includes(persona) ? 'doctor' : 'patient'
          me = () => jsonResponse(200, demo(role))
          return me()
        }
        if (url.endsWith('/demo/race')) return raceReply()
        if (url.endsWith('/auth/me')) return me()
        if (url.endsWith('/notifications')) return jsonResponse(200, { unread: 0, items: [] })
        if (url.endsWith('/doctors/7'))
          return jsonResponse(200, {
            id: 7, full_name: 'Dr. Meera Sharma', specialization: 'GP', bio: '', timezone: 'Europe/London',
            consultation_minutes: 30, next_available: null, available_count: null,
          })
        if (url.includes('/slots'))
          return jsonResponse(200, { date: '2027-01-12', doctor_timezone: 'Europe/London', slots: [] })
        return jsonResponse(200, [])
      }
      return Promise.resolve(reply())
    }),
  )
})
afterEach(() => vi.unstubAllGlobals())

it('enters the demo in one click', async () => {
  const user = userEvent.setup()
  const { router } = renderApp('/login')
  await user.click(await screen.findByRole('button', { name: /Dr. Meera/ }))
  await waitFor(() => expect(router.state.location.pathname).toBe('/doctor'))
  expect(personas).toEqual(['meera'])
})

it('says why when the demo cannot start', async () => {
  const original = globalThis.fetch
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) =>
    url.endsWith('/demo/sessions')
      ? Promise.resolve(jsonResponse(429, { error: { code: 'RATE_LIMITED', message: 'Too many attempts.' } }))
      : original(url, init),
  )
  const user = userEvent.setup()
  renderApp('/login')
  await user.click(await screen.findByRole('button', { name: /Asha/ }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts.')
})

it('switches person without signing out', async () => {
  me = () => jsonResponse(200, demo('patient'))
  const user = userEvent.setup()
  const { router } = renderApp('/patient')
  await user.selectOptions(await screen.findByLabelText('Viewing the demo as'), 'meera')
  await waitFor(() => expect(router.state.location.pathname).toBe('/doctor'))
})

it('runs the race and shows one winner', async () => {
  me = () => jsonResponse(200, demo('patient'))
  const user = userEvent.setup()
  renderApp('/patient/doctors/7')
  await user.click(await screen.findByRole('button', { name: 'Start the race' }))
  const result = await screen.findByRole('status', { name: 'Race result' })
  expect(result).toHaveTextContent('1 booked, 19 refused')
  const bots = within(screen.getByRole('list', { name: 'Attempts' })).getAllByRole('listitem')
  expect(bots).toHaveLength(20)
  expect(bots.filter((b) => /booked/i.test(b.textContent ?? ''))).toHaveLength(1)
})

it('hides demo tools from registered patients', async () => {
  me = () => jsonResponse(200, meBody('patient'))
  renderApp('/patient/doctors/7')
  await screen.findByRole('heading', { name: 'Choose a time' })
  expect(screen.queryByRole('button', { name: 'Start the race' })).not.toBeInTheDocument()
  expect(screen.queryByLabelText('Viewing the demo as')).not.toBeInTheDocument()
})
