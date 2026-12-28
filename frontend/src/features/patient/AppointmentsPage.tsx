import { Link, useSearchParams } from 'react-router'
import { useAppointments } from '../../api/hooks'
import { useAuth } from '../../app/auth-context'
import { EmptyState, ErrorState, PageLoader } from '../../components/States'
import { AppointmentList } from './AppointmentList'

export function AppointmentsPage() {
  const zone = useAuth().me?.user.timezone ?? 'UTC'
  const [params, setParams] = useSearchParams()
  const when = params.get('when') === 'past' ? 'past' : 'upcoming'
  const list = useAppointments(when)

  return (
    <>
      <section className="welcome-row">
        <div>
          <h1>My appointments</h1>
          <p className="muted">Times are in your zone, {zone}.</p>
        </div>
      </section>
      <div className="segmented" role="group" aria-label="Which appointments">
        {(['upcoming', 'past'] as const).map((value) => (
          <button
            key={value}
            type="button"
            aria-pressed={when === value}
            onClick={() => setParams(value === 'past' ? { when: 'past' } : {}, { replace: true })}
          >
            {value === 'upcoming' ? 'Upcoming' : 'Past and cancelled'}
          </button>
        ))}
      </div>
      {list.isPending ? (
        <PageLoader label="Loading appointments…" />
      ) : list.isError ? (
        <ErrorState message={list.error.message} onRetry={() => void list.refetch()} />
      ) : list.data.length === 0 ? (
        <EmptyState title={when === 'upcoming' ? 'No upcoming appointments' : 'Nothing here yet'}>
          <p>
            {when === 'upcoming'
              ? 'Your confirmed bookings will appear here.'
              : 'Finished and cancelled appointments will appear here.'}
          </p>
          <Link className="button primary" to="/patient/doctors">
            Find a doctor
          </Link>
        </EmptyState>
      ) : (
        <AppointmentList items={list.data} zone={zone} />
      )}
    </>
  )
}
