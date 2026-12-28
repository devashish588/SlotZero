import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, meBody, renderApp } from '../../test/render'

type Handler = (url: string, init?: RequestInit) => Response

function stubApi(handler: Handler) {
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => Promise.resolve(handler(url, init))),
  )
}

const signedOut: Handler = (url) =>
  url.endsWith('/auth/me')
    ? jsonResponse(401, { error: { code: 'UNAUTHENTICATED', message: 'Please sign in to continue.' } })
    : jsonResponse(404, {})

afterEach(() => vi.unstubAllGlobals())

async function fillAndSubmit() {
  const user = userEvent.setup()
  await user.type(await screen.findByLabelText('Email'), 'asha@slotzero.demo')
  await user.type(screen.getByLabelText('Password'), 'password-123')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
}

describe('LoginPage', () => {
  it('shows the demo banner', async () => {
    stubApi(signedOut)
    renderApp('/login')
    expect(await screen.findByText(/Demo: fictional data only/)).toBeInTheDocument()
  })

  it('shows the server message on wrong credentials', async () => {
    stubApi((url, init) =>
      url.endsWith('/auth/login') && init?.method === 'POST'
        ? jsonResponse(401, { error: { code: 'INVALID_CREDENTIALS', message: 'Email or password is incorrect.' } })
        : signedOut(url, init),
    )
    renderApp('/login')
    await fillAndSubmit()
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.')
  })

  it('sends a patient to /patient', async () => {
    stubApi((url, init) =>
      url.endsWith('/auth/login') ? jsonResponse(200, meBody('patient')) : signedOut(url, init),
    )
    const { router } = renderApp('/login')
    await fillAndSubmit()
    await waitFor(() => expect(router.state.location.pathname).toBe('/patient'))
    expect(await screen.findByRole('heading', { name: /Asha/ })).toBeInTheDocument()
  })

  it('sends a doctor to /doctor', async () => {
    stubApi((url, init) =>
      url.endsWith('/auth/login') ? jsonResponse(200, meBody('doctor')) : signedOut(url, init),
    )
    const { router } = renderApp('/login')
    await fillAndSubmit()
    await waitFor(() => expect(router.state.location.pathname).toBe('/doctor'))
  })

  it('redirects a signed-out visitor from /patient to /login', async () => {
    stubApi(signedOut)
    const { router } = renderApp('/patient')
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  })

  it('keeps a patient out of the doctor area', async () => {
    stubApi((url) => (url.endsWith('/auth/me') ? jsonResponse(200, meBody('patient')) : jsonResponse(404, {})))
    const { router } = renderApp('/doctor')
    await waitFor(() => expect(router.state.location.pathname).toBe('/patient'))
  })
})
