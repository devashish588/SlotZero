import { useSlots } from '../../api/hooks'
import { MAX_DAYS_AHEAD, type Slot } from '../../api/types'
import { ClockChangeNotes } from '../../components/ClockChangeNotes'
import { EmptyState, ErrorState } from '../../components/States'
import { addDays, dayInZone, formatDay, formatInZone, todayIn, zoneCity } from '../../lib/time'

interface Props {
  doctorId: number
  doctorZone: string
  zone: string
  date: string
  onDate: (date: string) => void
  onPick: (slot: Slot) => void
  excludeId?: number
}

/** Date navigation plus live open slots, in the patient's time with the doctor's beside it. */
export function SlotPicker({ doctorId, doctorZone, zone, date, onDate, onPick, excludeId }: Props) {
  const slots = useSlots(doctorId, date, excludeId)
  const today = todayIn(zone)
  const last = addDays(today, MAX_DAYS_AHEAD)
  const past = date < today

  return (
    <section aria-label="Open times">
      <div className="date-nav">
        <button
          type="button"
          className="button outline small"
          disabled={date <= today}
          onClick={() => onDate(addDays(date, -1))}
        >
          ← Previous day
        </button>
        <label className="date-field">
          <span>Date in {zoneCity(zone)}</span>
          <input
            type="date"
            value={date}
            min={today}
            max={last}
            onChange={(e) => e.target.value && onDate(e.target.value)}
          />
        </label>
        <button
          type="button"
          className="button outline small"
          disabled={date >= last}
          onClick={() => onDate(addDays(date, 1))}
        >
          Next day →
        </button>
      </div>
      <h3 className="day-heading">{formatDay(date)}</h3>
      <ClockChangeNotes zones={[zone, doctorZone]} from={date} to={date} />
      {past ? (
        <EmptyState title="This date is in the past">
          <p>Choose today or a later date.</p>
        </EmptyState>
      ) : slots.isPending ? (
        <div className="slot-grid" role="status" aria-label="Loading open times">
          {Array.from({ length: 8 }, (_, i) => (
            <span key={i} className="skeleton slot-skeleton" />
          ))}
        </div>
      ) : slots.isError ? (
        <ErrorState message={slots.error.message} onRetry={() => void slots.refetch()} />
      ) : slots.data.slots.length === 0 ? (
        <EmptyState title="No open times on this date">
          <p>The doctor may be fully booked or away. Try another day.</p>
        </EmptyState>
      ) : (
        <ul className="slot-grid">
          {slots.data.slots.map((slot) => (
            <li key={slot.start_at}>
              <button type="button" className="slot" onClick={() => onPick(slot)}>
                <strong>{formatInZone(slot.start_at, zone, 'time')}</strong>
                {doctorZone !== zone && (
                  <small>
                    {formatInZone(slot.start_at, doctorZone, 'time')} {zoneCity(doctorZone)}
                    {dayInZone(slot.start_at, doctorZone) !== date &&
                      `, ${formatInZone(slot.start_at, doctorZone, 'day')}`}
                  </small>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
