import { useAuth } from '../../app/auth-context'
import { EmptyState } from '../../components/States'

export function PatientHome() {
  const { me } = useAuth()
  const first = me?.user.full_name.split(' ')[0] ?? ''
  return (
    <>
      <section className="welcome-row">
        <div>
          <div className="eyebrow">
            <span /> YOUR CARE, IN SYNC
          </div>
          <h1>
            Good day, {first}
            <span className="text-accent">.</span>
          </h1>
          <p className="muted">Times on this page are shown in {me?.user.timezone}.</p>
        </div>
      </section>
      <EmptyState title="No upcoming appointments">
        <p>Your confirmed bookings will appear here.</p>
      </EmptyState>
    </>
  )
}
