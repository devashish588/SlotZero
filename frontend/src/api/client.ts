/** Thin fetch wrapper for the SlotZero API: same-origin cookies, CSRF header, typed errors. */

import type { Conflict } from './types'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  /** Bookings standing in the way of a schedule change, when the server lists them. */
  readonly conflicts: Conflict[]

  constructor(status: number, code: string, message: string, conflicts: Conflict[] = []) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.conflicts = conflicts
  }
}

let csrfToken: string | null = null

export function setCsrfToken(token: string | null): void {
  csrfToken = token
}

export interface ApiInit {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
}

const NETWORK_MESSAGE = "Can't reach SlotZero. Check your connection and try again."

export async function apiFetch<T>(path: string, init: ApiInit = {}): Promise<T> {
  const method = init.method ?? 'GET'
  const headers = new Headers({ Accept: 'application/json' })
  if (init.body !== undefined) headers.set('Content-Type', 'application/json')
  if (method !== 'GET' && csrfToken) headers.set('X-CSRF-Token', csrfToken)

  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers,
      credentials: 'same-origin',
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      signal: init.signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, 'NETWORK_ERROR', NETWORK_MESSAGE)
  }

  if (response.status === 204) return undefined as T
  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = (payload as { error?: { code?: string; message?: string; conflicts?: Conflict[] } } | null)?.error
    throw new ApiError(
      response.status,
      detail?.code ?? `HTTP_${response.status}`,
      detail?.message ?? 'Something went wrong. Please try again.',
      detail?.conflicts,
    )
  }
  return payload as T
}
