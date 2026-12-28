import { createContext, useContext } from 'react'
import type { Me, Zone } from '../api/types'
import type { Persona } from '../features/demo/people'

export interface RegisterInput {
  full_name: string
  email: string
  password: string
  timezone: Zone
}

export interface AuthValue {
  me: Me | null
  loading: boolean
  /** Set when we couldn't find out who is signed in (not when nobody is). */
  error: Error | null
  retry: () => void
  login: (email: string, password: string) => Promise<Me>
  register: (input: RegisterInput) => Promise<Me>
  /** Sign in as a demo person inside this visitor's private copy. */
  enterDemo: (persona: Persona) => Promise<Me>
  logout: () => Promise<void>
  setTimezone: (zone: Zone) => Promise<Me>
}

export const AuthContext = createContext<AuthValue | null>(null)

export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>')
  return value
}
