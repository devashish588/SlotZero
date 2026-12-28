import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { jsonResponse, meBody, renderApp } from '../test/render'

afterEach(() => vi.unstubAllGlobals())

it('signing out lands on the login page and stays there', async () => {
  let signedIn = true
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      if (url.endsWith('/auth/logout')) {
        signedIn = false
        return Promise.resolve(new Response(null, { status: 204 }))
      }
      if (url.endsWith('/auth/me')) {
        return Promise.resolve(
          signedIn
            ? jsonResponse(200, meBody('patient'))
            : jsonResponse(401, { error: { code: 'UNAUTHENTICATED', message: 'Please sign in.' } }),
        )
      }
      return Promise.resolve(jsonResponse(404, {}))
    }),
  )
  const { router } = renderApp('/patient')
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Sign out' }))
  await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument()
  await new Promise((resolve) => setTimeout(resolve, 50))
  expect(router.state.location.pathname).toBe('/login')
})

it('a failed sign-out keeps you signed in and says so', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      if (url.endsWith('/auth/logout')) return Promise.reject(new TypeError('offline'))
      if (url.endsWith('/auth/me')) return Promise.resolve(jsonResponse(200, meBody('patient')))
      return Promise.resolve(jsonResponse(404, {}))
    }),
  )
  const { router } = renderApp('/patient')
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Sign out' }))
  expect(await screen.findByText(/Couldn't sign you out/)).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/patient')
})

it('signing out with an already-expired session still lands on login', async () => {
  let calls = 0
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      const gone = jsonResponse(401, { error: { code: 'UNAUTHENTICATED', message: 'Please sign in.' } })
      if (url.endsWith('/auth/logout')) return Promise.resolve(gone)
      if (url.endsWith('/auth/me')) return Promise.resolve(calls++ === 0 ? jsonResponse(200, meBody('patient')) : gone)
      return Promise.resolve(jsonResponse(404, {}))
    }),
  )
  const { router } = renderApp('/patient')
  await userEvent.setup().click(await screen.findByRole('button', { name: 'Sign out' }))
  await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
})

it('a patient changes their time zone from the top bar', async () => {
  let zone = 'Asia/Kolkata'
  const sent: unknown[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/me') && init?.method === 'PATCH') {
        sent.push(JSON.parse(String(init.body)))
        zone = 'Europe/London'
      }
      const me = meBody('patient')
      me.user.timezone = zone
      if (url.endsWith('/me')) return Promise.resolve(jsonResponse(200, me))
      if (url.endsWith('/notifications')) return Promise.resolve(jsonResponse(200, { unread: 0, items: [] }))
      return Promise.resolve(jsonResponse(200, []))
    }),
  )
  renderApp('/patient')
  await userEvent.setup().selectOptions(await screen.findByLabelText('Your time zone'), 'Europe/London')
  expect(await screen.findByText('Times on this page are in Europe/London.')).toBeInTheDocument()
  expect(sent).toEqual([{ timezone: 'Europe/London' }])
})

it('an outage while checking sign-in offers a retry instead of the login page', async () => {
  let down = true
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) =>
      Promise.resolve(
        down
          ? jsonResponse(500, { error: { code: 'INTERNAL_ERROR', message: 'Something went wrong.' } })
          : url.endsWith('/auth/me')
            ? jsonResponse(200, meBody('patient'))
            : jsonResponse(200, url.endsWith('/notifications') ? { unread: 0, items: [] } : []),
      ),
    ),
  )
  const { router } = renderApp('/patient')
  const retry = await screen.findByRole('button', { name: 'Try again' })
  expect(router.state.location.pathname).toBe('/patient')
  down = false
  await userEvent.setup().click(retry)
  expect(await screen.findByRole('button', { name: 'Sign out' })).toBeInTheDocument()
})

it('a crash shows a friendly page, not a stack trace', async () => {
  const quiet = vi.spyOn(console, 'error').mockImplementation(() => undefined)
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) =>
      Promise.resolve(jsonResponse(200, url.endsWith('/auth/me') ? meBody('patient') : { items: null })),
    ),
  )
  renderApp('/patient')
  expect(await screen.findByRole('heading', { name: 'Something went wrong' })).toBeInTheDocument()
  expect(document.body.textContent).not.toMatch(/TypeError|node_modules/)
  quiet.mockRestore()
})

it('never shows one person the previous person\'s appointments', async () => {
  const asha = meBody('patient')
  const bob = { ...meBody('patient', 'Bob Lee'), csrf_token: 'csrf-2' }
  bob.user = { ...bob.user, id: 2 }
  let who = asha
  const appointment = {
    id: 9,
    status: 'confirmed',
    start_at: '2099-01-12T10:00:00Z',
    end_at: '2099-01-12T10:30:00Z',
    can_change: true,
    cancel_reason: null,
    doctor: { id: 7, full_name: 'Dr. Secret Visit', specialization: 'GP', timezone: 'Europe/London' },
    patient: { id: 1, full_name: 'Asha Verma', timezone: 'Asia/Kolkata' },
  }
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      if (url.endsWith('/auth/me')) return Promise.resolve(jsonResponse(200, who))
      if (url.endsWith('/notifications')) return Promise.resolve(jsonResponse(200, { unread: 0, items: [] }))
      // Bob's own list is slow to arrive.
      if (url.includes('/appointments'))
        return who === asha ? Promise.resolve(jsonResponse(200, [appointment])) : new Promise(() => undefined)
      return Promise.resolve(jsonResponse(200, []))
    }),
  )
  const { client } = renderApp('/patient/appointments')
  expect(await screen.findByText(/Dr. Secret Visit/)).toBeInTheDocument()
  who = bob // signed in from another tab
  void client.refetchQueries({ queryKey: ['me'] })
  expect(await screen.findByText('Bob Lee')).toBeInTheDocument()
  expect(screen.queryByText(/Dr. Secret Visit/)).not.toBeInTheDocument()
})

it('changing time zone asks for date-based results again', async () => {
  const urls: string[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      urls.push(url)
      if (url.endsWith('/me')) return Promise.resolve(jsonResponse(200, meBody('patient')))
      if (url.endsWith('/notifications')) return Promise.resolve(jsonResponse(200, { unread: 0, items: [] }))
      return Promise.resolve(jsonResponse(200, []))
    }),
  )
  renderApp('/patient/doctors')
  const searches = () => urls.filter((u) => u.includes('/doctors')).length
  const picker = await screen.findByLabelText('Your time zone')
  await waitFor(() => expect(searches()).toBe(1))
  await userEvent.setup().selectOptions(picker, 'Europe/London')
  await waitFor(() => expect(searches()).toBe(2))
})

it('an outage on the front page is not treated as signed out', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(() => Promise.resolve(jsonResponse(500, { error: { code: 'INTERNAL_ERROR', message: 'Down.' } }))),
  )
  const { router } = renderApp('/')
  expect(await screen.findByRole('button', { name: 'Try again' })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/')
})
