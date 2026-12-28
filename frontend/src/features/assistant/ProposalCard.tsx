import { useState } from 'react'
import { useBook, useCancel, useReschedule } from '../../api/hooks'
import type { Proposal } from '../../api/types'
import { TimePair } from '../../components/TimePair'
import { formatInZone } from '../../lib/time'

const COPY = {
  book: { title: 'Book', button: 'Confirm booking', done: 'Booked.' },
  cancel: { title: 'Cancel', button: 'Yes, cancel it', done: 'Cancelled.' },
  reschedule: { title: 'Move', button: 'Move appointment', done: 'Moved.' },
} as const

/** The assistant can only suggest. This button sends the same request as the rest of the app. */
export function ProposalCard({ proposal: p, zone }: { proposal: Proposal; zone: string }) {
  const id = p.appointment_id ?? 0
  const book = useBook()
  const cancel = useCancel(id)
  const reschedule = useReschedule(id)
  const [key] = useState(() => crypto.randomUUID())
  const copy = COPY[p.kind]
  const action = { book, cancel, reschedule }[p.kind]

  const confirm = () => {
    if (p.kind === 'book') book.mutate({ doctorId: p.doctor_id, startAt: p.start_at, idempotencyKey: key })
    else if (p.kind === 'cancel') cancel.mutate()
    else reschedule.mutate(p.start_at)
  }

  return (
    <div className="proposal" role="group" aria-label={`${copy.title} with ${p.doctor_name}`}>
      <h3>
        {copy.title} with {p.doctor_name}
      </h3>
      {p.current_start_at && <p className="muted">Now {formatInZone(p.current_start_at, zone, 'datetime')}</p>}
      <TimePair
        iso={p.start_at}
        endIso={p.end_at}
        zone={zone}
        otherZone={p.doctor_timezone}
        otherLabel="Doctor's time"
      />
      {action.error && (
        <p className="field-error" role="alert">
          {action.error.message}
        </p>
      )}
      {action.isSuccess ? (
        <p className="proposal-done" role="status">
          {copy.done}
        </p>
      ) : (
        <button
          type="button"
          className={`button small ${p.kind === 'cancel' ? 'danger' : 'primary'}`}
          disabled={action.isPending}
          onClick={confirm}
        >
          {action.isPending ? 'Working…' : copy.button}
        </button>
      )}
    </div>
  )
}
