import { Link } from 'react-router'
import { useAppointments } from '../../api/hooks'
import { useAuth } from '../../app/auth-context'
import { EmptyState, ErrorState, PageLoader } from '../../components/States'
import { NextAppointmentCard } from './NextAppointmentCard'
import { AppointmentList } from './AppointmentList'

export function PatientHome() {
  const { me } = useAuth()
  const upcoming = useAppointments('upcoming')
  const zone = me?.user.timezone ?? 'UTC'
  const [next, ...later] = upcoming.data ?? []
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
      {upcoming.isPending ? (
        <PageLoader label="Loading appointments…" />
      ) : upcoming.isError ? (
        <ErrorState message={upcoming.error.message} onRetry={() => void upcoming.refetch()} />
      ) : next ? (
        <>
          <NextAppointmentCard appointment={next} zone={zone} />
          {later.length > 0 && (
            <>
              <h2 className="section-title">Also coming up</h2>
              <AppointmentList items={later.slice(0, 3)} zone={zone} />
              {later.length > 3 && (
                <Link to="/patient/appointments">See all {later.length + 1} upcoming</Link>
              )}
            </>
          )}
        </>
      ) : (
        <EmptyState title="No upcoming appointments">
          <p>Find a doctor and choose a time that suits you. We'll show it in your time zone.</p>
        </EmptyState>
      )}
    </>
  )
}
