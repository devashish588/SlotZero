import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { ApiError } from '../../api/client'
import type { Me } from '../../api/types'
import { useAuth } from '../../app/auth-context'
import { homeFor } from '../../app/homeFor'
import { PageLoader } from '../../components/States'
import { TryAs } from '../demo/TryAs'
import { AuthLayout } from './AuthLayout'

export function LoginPage() {
  const { me, loading, login, enterDemo } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (loading) return <PageLoader />
  if (me && !submitting) return <Navigate to={homeFor(me.user.role)} replace />

  const signIn = async (attempt: () => Promise<Me>) => {
    setError(null)
    setSubmitting(true)
    try {
      const next = await attempt()
      const from = (location.state as { from?: string } | null)?.from
      const home = homeFor(next.user.role)
      navigate(from && from.startsWith(home) ? from : home, { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong. Please try again.')
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout>
      <div className="auth-card">
        <div className="eyebrow">
          <span /> WELCOME BACK
        </div>
        <h2>Sign in to SlotZero</h2>
        <p className="muted">Doctors manage their hours; patients book in their own time zone.</p>
        {error && (
          <div className="notice error" role="alert">
            <span aria-hidden="true">!</span>
            <div className="notice-body">{error}</div>
          </div>
        )}
        <TryAs busy={submitting} onPick={(persona) => void signIn(() => enterDemo(persona))} />
        <p className="or">or sign in with an account</p>
        <form className="form-stack" onSubmit={(event: FormEvent) => {
            event.preventDefault()
            void signIn(() => login(email, password))
          }} noValidate>
          <label>
            Email
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label>
            Password
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          <button className="button primary full" type="submit" disabled={submitting}>
            {submitting ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <p className="auth-switch">
          New patient? <Link to="/register">Create an account</Link>
        </p>
      </div>
    </AuthLayout>
  )
}
