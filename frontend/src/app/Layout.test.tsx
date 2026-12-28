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
  expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't sign you out")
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
