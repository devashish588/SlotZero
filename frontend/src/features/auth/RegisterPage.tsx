import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { ApiError } from '../../api/client'
import { ZONES, type Zone } from '../../api/types'
import { useAuth } from '../../app/auth-context'
import { homeFor } from '../../app/homeFor'
import { PageLoader } from '../../components/States'
import { AuthLayout } from './AuthLayout'

function guessZone(): Zone {
  const local = Intl.DateTimeFormat().resolvedOptions().timeZone
  return (ZONES as readonly string[]).includes(local) ? (local as Zone) : 'Asia/Kolkata'
}

export function RegisterPage() {
  const { me, loading, register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ full_name: '', email: '', password: '', timezone: guessZone() })
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (loading) return <PageLoader />
  if (me && !submitting) return <Navigate to={homeFor(me.user.role)} replace />

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    if (form.password.length < 10) {
      setError('Use a password with at least 10 characters.')
      return
    }
    setSubmitting(true)
    try {
      await register(form)
      navigate('/patient', { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong. Please try again.')
      setSubmitting(false)
    }
  }

  const set = (field: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [field]: value }))

  return (
    <AuthLayout>
      <div className="auth-card">
        <div className="eyebrow">
          <span /> PATIENT ACCOUNT
        </div>
        <h2>Create your account</h2>
        <p className="muted">Use a made-up name and email. This is a demo.</p>
        {error && (
          <div className="notice error" role="alert">
            <span aria-hidden="true">!</span>
            <div className="notice-body">{error}</div>
          </div>
        )}
        <form className="form-stack" onSubmit={onSubmit} noValidate>
          <label>
            Full name
            <input autoComplete="name" required value={form.full_name} onChange={(e) => set('full_name')(e.target.value)} />
          </label>
          <label>
            Email
            <input type="email" autoComplete="email" required value={form.email} onChange={(e) => set('email')(e.target.value)} />
          </label>
          <label>
            Password
            <input
              type="password"
              autoComplete="new-password"
              required
              minLength={10}
              value={form.password}
              onChange={(e) => set('password')(e.target.value)}
            />
            <small className="field-help">At least 10 characters.</small>
          </label>
          <label>
            Your time zone
            <select value={form.timezone} onChange={(e) => set('timezone')(e.target.value)}>
              {ZONES.map((zone) => (
                <option key={zone} value={zone}>
                  {zone}
                </option>
              ))}
            </select>
            <small className="field-help">Appointment times are shown in this zone. You can change it later.</small>
          </label>
          <button className="button primary full" type="submit" disabled={submitting}>
            {submitting ? 'Creating account…' : 'Create account'}
          </button>
        </form>
        <p className="auth-switch">
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      </div>
    </AuthLayout>
  )
}
