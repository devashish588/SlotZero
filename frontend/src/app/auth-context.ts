import { createContext, useContext } from 'react'
import type { Me, Zone } from '../api/types'

export interface RegisterInput {
  full_name: string
  email: string
  password: string
  timezone: Zone
}

export interface AuthValue {
  me: Me | null
  loading: boolean
  login: (email: string, password: string) => Promise<Me>
  register: (input: RegisterInput) => Promise<Me>
  logout: () => Promise<void>
  setTimezone: (zone: Zone) => Promise<Me>
}

export const AuthContext = createContext<AuthValue | null>(null)

export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>')
  return value
}
