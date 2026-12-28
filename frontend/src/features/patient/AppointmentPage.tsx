import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useAppointment, useCancel, useHistory } from '../../api/hooks'
import type { AppointmentEvent } from '../../api/types'
import { useAuth } from '../../app/auth-context'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorState, PageLoader } from '../../components/States'
import { StatusPill } from '../../components/StatusPill'
import { TimePair } from '../../components/TimePair'
import { useToast } from '../../components/toast-context'
import { formatInZone } from '../../lib/time'

const VERBS = { booked: 'Booked', cancelled: 'Cancelled', rescheduled: 'Moved' } as const

function HistoryItem({ event, zone }: { event: AppointmentEvent; zone: string }) {
  const at = (iso: string) => formatInZone(iso, zone, 'datetime')
  return (
    <li>
      <strong>
        {VERBS[event.action]} by {event.actor_name}
      </strong>
      <span>{at(event.created_at)}</span>
      {event.action === 'rescheduled' && event.old_start_at && event.new_start_at && (
        <span>
          From {at(event.old_start_at)} to {at(event.new_start_at)}
        </span>
      )}
      {event.reason && <span>Reason: {event.reason}</span>}
    </li>
  )
}

export function AppointmentPage() {
  const id = Number(useParams().id)
  const zone = useAuth().me?.user.timezone ?? 'UTC'
  const appointment = useAppointment(id)
  const history = useHistory(id)
  const cancel = useCancel(id)
  const showToast = useToast()
  const [confirming, setConfirming] = useState(false)

  if (appointment.isPending) return <PageLoader label="Loading appointment…" />
  if (appointment.isError)
    return <ErrorState message={appointment.error.message} onRetry={() => void appointment.refetch()} />
  const a = appointment.data
  const upcoming = a.status === 'confirmed' && Date.parse(a.end_at) > appointment.dataUpdatedAt

  const onCancel = async () => {
    try {
      await cancel.mutateAsync()
      setConfirming(false)
      showToast('Appointment cancelled. The time is available again.')
    } catch {
      // The dialog stays open and shows the server's message.
    }
  }

  return (
    <>
      <Link className="back-link" to="/patient/appointments">
        ← My appointments
      </Link>
      <section className="card">
        <div className="card-title">
          <div>
            <h1>{a.doctor.full_name}</h1>
            <p className="specialty">{a.doctor.specialization}</p>
          </div>
          <StatusPill status={a.status} />
        </div>
        <TimePair iso={a.start_at} zone={zone} otherZone={a.doctor.timezone} otherLabel="Doctor's time" />
        {a.cancel_reason && <p>Reason: {a.cancel_reason}</p>}
        {a.can_change ? (
          <div className="actions">
            <Link className="button primary" to={`/patient/appointments/${a.id}/reschedule`}>
              Reschedule
            </Link>
            <button
              type="button"
              className="button danger"
              onClick={() => {
                cancel.reset()
                setConfirming(true)
              }}
            >
              Cancel appointment
            </button>
          </div>
        ) : (
          upcoming && (
            <p className="muted">
              This appointment can't be changed online less than 2 hours before it starts.
            </p>
          )
        )}
      </section>
      <section className="card">
        <h2>History</h2>
        {history.isPending ? (
          <PageLoader label="Loading history…" />
        ) : history.isError ? (
          <ErrorState message={history.error.message} onRetry={() => void history.refetch()} />
        ) : (
          <ol className="history">
            {history.data.map((event) => (
              <HistoryItem key={`${event.action}-${event.created_at}`} event={event} zone={zone} />
            ))}
          </ol>
        )}
      </section>
      {confirming && (
        <ConfirmDialog
          title="Cancel this appointment?"
          confirmLabel="Yes, cancel it"
          busyLabel="Cancelling…"
          cancelLabel="Keep it"
          danger
          busy={cancel.isPending}
          error={cancel.error?.message}
          onConfirm={() => void onCancel()}
          onClose={() => setConfirming(false)}
        >
          <p>
            {a.doctor.full_name}, {formatInZone(a.start_at, zone, 'datetime')}. Someone else will be able to
            book this time.
          </p>
        </ConfirmDialog>
      )}
    </>
  )
}
