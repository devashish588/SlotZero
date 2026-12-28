import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router'
import { Brand } from '../components/Brand'
import { NotificationBell } from '../components/NotificationBell'
import { useToast } from '../components/toast-context'
import { DemoBanner } from '../components/DemoBanner'
import { AssistantPanel } from '../features/assistant/AssistantPanel'
import { PersonSwitcher } from '../features/demo/PersonSwitcher'
import { ZonePicker } from './ZonePicker'
import { useAuth } from './auth-context'

const NAV = {
  patient: [
    { to: '/patient', label: 'Home', icon: '⌂', end: true },
    { to: '/patient/doctors', label: 'Find a doctor', icon: '⌕', end: false },
    { to: '/patient/appointments', label: 'My appointments', icon: '▦', end: false },
  ],
  doctor: [
    { to: '/doctor', label: 'Today', icon: '⌂', end: true },
    { to: '/doctor/calendar', label: 'Calendar', icon: '▦', end: false },
    { to: '/doctor/schedule', label: 'Hours and time off', icon: '◷', end: false },
  ],
} as const

function initials(name: string): string {
  const parts = name.replace(/^Dr\.\s*/, '').split(/\s+/)
  return parts.map((p) => p[0] ?? '').join('').slice(0, 2).toUpperCase()
}

export function AppLayout() {
  const { me, logout } = useAuth()
  const navigate = useNavigate()
  const showToast = useToast()
  const [menuOpen, setMenuOpen] = useState(false)
  if (!me) return null
  const { user } = me
  const items = user.role === 'doctor' ? NAV.doctor : NAV.patient

  const signOut = async () => {
    try {
      await logout()
    } catch {
      showToast("Couldn't sign you out. Check your connection and try again.", 'error')
      return
    }
    navigate('/login', { replace: true })
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className={`sidebar${menuOpen ? ' open' : ''}`} aria-label="Main navigation">
        <Brand light />
        <div className="sidebar-section-label">WORKSPACE</div>
        <nav>
          {items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
              onClick={() => setMenuOpen(false)}
            >
              <span className="nav-icon" aria-hidden="true">
                {item.icon}
              </span>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <PersonSwitcher />
          <div className="profile-mini">
            <div className="avatar" aria-hidden="true">
              {initials(user.full_name)}
            </div>
            <div className="profile-copy">
              <strong>{user.full_name}</strong>
              <small>
                {user.role === 'doctor' ? 'Doctor' : 'Patient'} · {user.timezone}
              </small>
            </div>
          </div>
        </div>
      </aside>
      <div className="main-area">
        <DemoBanner />
        <header className="topbar">
          <button
            type="button"
            className="menu-button"
            aria-expanded={menuOpen}
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            onClick={() => setMenuOpen((open) => !open)}
          >
            ☰
          </button>
          {user.role === 'patient' ? (
            <ZonePicker zone={user.timezone} />
          ) : (
            // A doctor's zone is part of their schedule, so it changes there.
            <Link className="timezone-chip" to="/doctor/schedule">
              <span className="live-dot" aria-hidden="true" />
              {user.timezone}
            </Link>
          )}
          <NotificationBell role={user.role} zone={user.timezone} />
          <button type="button" className="button outline small" onClick={signOut}>
            Sign out
          </button>
        </header>
        <main id="main" className="content-wrap">
          <Outlet />
        </main>
        <footer className="app-footer">
          <span>SlotZero · conflict-free scheduling</span>
          <span>Times shown in {user.timezone}</span>
        </footer>
        {user.role === 'patient' && <AssistantPanel key={user.id} zone={user.timezone} />}
      </div>
    </div>
  )
}
