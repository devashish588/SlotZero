import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiFetch, setCsrfToken } from './client'

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
  setCsrfToken(null)
})

describe('apiFetch', () => {
  it('sends the CSRF header on writes after setCsrfToken', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }))
    vi.stubGlobal('fetch', fetchMock)
    setCsrfToken('t')
    await apiFetch('/me', { method: 'PATCH', body: { timezone: 'Europe/London' } })
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/v1/me')
    expect(new Headers(init.headers).get('X-CSRF-Token')).toBe('t')
    expect(init.credentials).toBe('same-origin')
    expect(init.body).toBe(JSON.stringify({ timezone: 'Europe/London' }))
  })

  it('does not send the CSRF header on GET', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, {}))
    vi.stubGlobal('fetch', fetchMock)
    setCsrfToken('t')
    await apiFetch('/auth/me')
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(new Headers(init.headers).has('X-CSRF-Token')).toBe(false)
  })

  it('turns an error body into ApiError with code and message', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(409, { error: { code: 'SLOT_TAKEN', message: 'Someone just booked that time.' } }),
      ),
    )
    const error = await apiFetch('/appointments', { method: 'POST', body: {} }).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 409, code: 'SLOT_TAKEN', message: 'Someone just booked that time.' })
  })

  it('returns undefined for 204', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })))
    await expect(apiFetch('/auth/logout', { method: 'POST' })).resolves.toBeUndefined()
  })

  it('maps a network failure to NETWORK_ERROR', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const error = await apiFetch('/auth/me').catch((e: unknown) => e)
    expect(error).toMatchObject({
      code: 'NETWORK_ERROR',
      message: "Can't reach SlotZero. Check your connection and try again.",
    })
  })

  it('maps a non-JSON error to a generic message', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>Bad gateway</html>', { status: 502 })))
    const error = await apiFetch('/auth/me').catch((e: unknown) => e)
    expect(error).toMatchObject({ status: 502, code: 'HTTP_502' })
  })
})
