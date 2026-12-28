import { useAuth } from '../../app/auth-context'
import { EmptyState } from '../../components/States'

export function DoctorHome() {
  const { me } = useAuth()
  const surname = me?.user.full_name.replace(/^Dr\.\s*/, '').split(' ').slice(-1)[0] ?? ''
  return (
    <>
      <section className="welcome-row">
        <div>
          <div className="eyebrow">
            <span /> DOCTOR WORKSPACE
          </div>
          <h1>
            Good day, Dr. {surname}
            <span className="text-accent">.</span>
          </h1>
          <p className="muted">Your schedule and patients, in {me?.user.timezone}.</p>
        </div>
      </section>
      <EmptyState title="No appointments today">
        <p>Bookings appear here as patients reserve open slots.</p>
      </EmptyState>
    </>
  )
}
