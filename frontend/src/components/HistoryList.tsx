import { useHistory } from '../api/hooks'
import type { AppointmentEvent } from '../api/types'
import { formatInZone } from '../lib/time'
import { ErrorState, PageLoader } from './States'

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

/** Who did what to an appointment, and when. */
export function HistoryList({ appointmentId, zone }: { appointmentId: number; zone: string }) {
  const history = useHistory(appointmentId)
  if (history.isPending) return <PageLoader label="Loading history…" />
  if (history.isError)
    return <ErrorState message={history.error.message} onRetry={() => void history.refetch()} />
  return (
    <ol className="history">
      {history.data.map((event) => (
        <HistoryItem key={`${event.action}-${event.created_at}`} event={event} zone={zone} />
      ))}
    </ol>
  )
}
