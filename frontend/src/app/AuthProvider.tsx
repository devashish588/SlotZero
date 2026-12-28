import { useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useCallback, useMemo, type ReactNode } from 'react'
import { ApiError, apiFetch, setCsrfToken } from '../api/client'
import type { Me } from '../api/types'
import { AuthContext, type AuthValue } from './auth-context'

const ME_KEY = ['me'] as const

async function requestMe(): Promise<Me | null> {
  try {
    return await apiFetch<Me>('/auth/me')
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

/**
 * The one place that decides who is signed in. When the person changes, by any route (sign-in,
 * sign-out, demo switch, another tab), every other cached response is dropped first, so nobody
 * is ever shown someone else's data.
 */
function adopt(queryClient: QueryClient, next: Me | null): Me | null {
  if (queryClient.getQueryData<Me | null>(ME_KEY)?.user.id !== next?.user.id)
    queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== ME_KEY[0] })
  setCsrfToken(next?.csrf_token ?? null)
  return next
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const query = useQuery({
    queryKey: ME_KEY,
    queryFn: async () => adopt(queryClient, await requestMe()),
    staleTime: 60_000,
  })
  const me = query.data ?? null
  setCsrfToken(me?.csrf_token ?? null)

  const accept = useCallback(
    (next: Me) => {
      queryClient.setQueryData(ME_KEY, adopt(queryClient, next))
      return next
    },
    [queryClient],
  )

  const value = useMemo<AuthValue>(
    () => ({
      me,
      loading: query.isPending,
      error: query.isLoadingError ? query.error : null,
      retry: () => void query.refetch(),
      login: async (email, password) =>
        accept(await apiFetch<Me>('/auth/login', { method: 'POST', body: { email, password } })),
      register: async (input) => accept(await apiFetch<Me>('/auth/register', { method: 'POST', body: input })),
      enterDemo: async (persona) =>
        accept(await apiFetch<Me>('/demo/sessions', { method: 'POST', body: { persona } })),
      logout: async () => {
        try {
          await apiFetch<void>('/auth/logout', { method: 'POST' })
        } catch (error) {
          // An expired session is already signed out; anything else leaves the cookie live.
          if (!(error instanceof ApiError && error.status === 401)) throw error
        }
        // Set "me" rather than clearing the cache, which would leave the old user on screen.
        queryClient.setQueryData(ME_KEY, adopt(queryClient, null))
      },
      setTimezone: async (zone) => {
        const next = accept(await apiFetch<Me>('/me', { method: 'PATCH', body: { timezone: zone } }))
        // The server reads dates in the person's zone, so date-based results are now different.
        for (const key of ['doctors', 'slots']) void queryClient.invalidateQueries({ queryKey: [key] })
        return next
      },
    }),
    [me, query, accept, queryClient],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
