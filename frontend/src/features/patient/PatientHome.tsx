import { Link } from 'react-router'
import { useAppointments } from '../../api/hooks'
import { useAuth } from '../../app/auth-context'
import { EmptyState, ErrorState, PageLoader } from '../../components/States'
import { AppointmentList } from './AppointmentList'

export function PatientHome() {
  const { me } = useAuth()
  const upcoming = useAppointments('upcoming')
  const zone = me?.user.timezone ?? 'UTC'
  return (
    <>
      <section className="welcome-row">
        <div>
          <h1>
            Good day, {me?.user.full_name.split(' ')[0]}
            <span className="text-accent">.</span>
          </h1>
          <p className="muted">Times on this page are in {zone}.</p>
        </div>
        <Link className="button primary" to="/patient/doctors">
          Find a doctor
        </Link>
      </section>
      <h2 className="section-title">Your next appointments</h2>
      {upcoming.isPending ? (
        <PageLoader label="Loading appointments…" />
      ) : upcoming.isError ? (
        <ErrorState message={upcoming.error.message} onRetry={() => void upcoming.refetch()} />
      ) : upcoming.data.length === 0 ? (
        <EmptyState title="No upcoming appointments">
          <p>Your confirmed bookings will appear here.</p>
        </EmptyState>
      ) : (
        <>
          <AppointmentList items={upcoming.data.slice(0, 3)} zone={zone} />
          {upcoming.data.length > 3 && (
            <Link to="/patient/appointments">See all {upcoming.data.length} upcoming</Link>
          )}
        </>
      )}
    </>
  )
}
