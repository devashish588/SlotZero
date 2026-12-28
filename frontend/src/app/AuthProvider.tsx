import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useMemo, type ReactNode } from 'react'
import { ApiError, apiFetch, setCsrfToken } from '../api/client'
import type { Me } from '../api/types'
import { AuthContext, type AuthValue } from './auth-context'

const ME_KEY = ['me'] as const

async function fetchMe(): Promise<Me | null> {
  try {
    return await apiFetch<Me>('/auth/me')
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: ME_KEY, queryFn: fetchMe, staleTime: 60_000 })
  const me = query.data ?? null
  setCsrfToken(me?.csrf_token ?? null)

  const accept = useCallback(
    (next: Me) => {
      setCsrfToken(next.csrf_token)
      queryClient.setQueryData(ME_KEY, next)
      return next
    },
    [queryClient],
  )

  /** Drop every cached response except "me", so one person's data never shows for another. */
  const forgetOthers = useCallback(
    () => queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== ME_KEY[0] }),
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
      enterDemo: async (persona) => {
        const next = await apiFetch<Me>('/demo/sessions', { method: 'POST', body: { persona } })
        accept(next)
        forgetOthers()
        return next
      },
      logout: async () => {
        try {
          await apiFetch<void>('/auth/logout', { method: 'POST' })
        } catch (error) {
          // An expired session is already signed out; anything else leaves the cookie live.
          if (!(error instanceof ApiError && error.status === 401)) throw error
        }
        setCsrfToken(null)
        // Keep the observed "me" query (clear() would detach it and leave the old user on
        // screen); set it to signed-out and drop every other cached response.
        queryClient.setQueryData(ME_KEY, null)
        forgetOthers()
      },
      setTimezone: async (zone) =>
        accept(await apiFetch<Me>('/me', { method: 'PATCH', body: { timezone: zone } })),
    }),
    [me, query, accept, forgetOthers, queryClient],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}


