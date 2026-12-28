import type { ReactNode } from 'react'
import { Brand } from '../../components/Brand'
import { DemoBanner } from '../../components/DemoBanner'

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="auth-page">
      <DemoBanner />
      <div className="auth-shell">
        <section className="auth-visual" aria-hidden="true">
          <Brand light decorative />
          <div className="auth-visual-copy">
            <div className="eyebrow light">
              <span /> ONE APPOINTMENT, THREE TIME ZONES
            </div>
            <h1>
              Good care
              <br />
              starts with
              <br />
              <em>good timing.</em>
            </h1>
            <p>Book a doctor anywhere and see every appointment in your own local time. Never double-booked.</p>
            <ul className="zone-strip">
              <li>
                <strong>15:30</strong>
                <span>Asia/Kolkata</span>
              </li>
              <li className="current">
                <strong>10:00</strong>
                <span>Europe/London</span>
              </li>
              <li>
                <strong>05:00</strong>
                <span>America/New_York</span>
              </li>
            </ul>
          </div>
        </section>
        <main className="auth-main" id="main">
          <div className="auth-mobile-brand">
            <Brand />
          </div>
          {children}
        </main>
      </div>
    </div>
  )
}
