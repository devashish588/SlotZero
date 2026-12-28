import { useAppointments } from '../../api/hooks'
import { useAuth } from '../../app/auth-context'
import { EmptyState, ErrorState, PageLoader } from '../../components/States'
import { formatInZone, zoneCity } from '../../lib/time'

export function DoctorHome() {
  const { me } = useAuth()
  const upcoming = useAppointments('upcoming')
  const zone = me?.user.timezone ?? 'UTC'
  const surname = me?.user.full_name.split(' ').at(-1)
  return (
    <>
      <section className="welcome-row">
        <div>
          <h1>
            Good day, Dr. {surname}
            <span className="text-accent">.</span>
          </h1>
          <p className="muted">Your bookings, in {zone}.</p>
        </div>
      </section>
      <h2 className="section-title">Upcoming bookings</h2>
      {upcoming.isPending ? (
        <PageLoader label="Loading bookings…" />
      ) : upcoming.isError ? (
        <ErrorState message={upcoming.error.message} onRetry={() => void upcoming.refetch()} />
      ) : upcoming.data.length === 0 ? (
        <EmptyState title="No upcoming bookings">
          <p>Bookings appear here as patients reserve open times.</p>
        </EmptyState>
      ) : (
        <ul className="appointment-list">
          {upcoming.data.map((a) => (
            <li key={a.id} className="appointment-row">
              <span>
                <strong>{formatInZone(a.start_at, zone, 'datetime')}</strong>
                <small>{a.patient.full_name}</small>
              </span>
              <small>
                Patient in {zoneCity(a.patient.timezone)}: {formatInZone(a.start_at, a.patient.timezone, 'time')}
              </small>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
