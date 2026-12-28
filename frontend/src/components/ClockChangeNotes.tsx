import { useClockChanges } from '../api/hooks'
import type { ClockChange } from '../api/types'
import { shortDay, zoneCity } from '../lib/time'

function minuteBefore(clock: string): string {
  const [h = 0, m = 0] = clock.split(':').map(Number)
  const total = (h * 60 + m + 1439) % 1440
  return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`
}

const forward = (c: ClockChange) => c.local_after > c.local_before

function explain(c: ClockChange, zone: string): string {
  const change = `Clocks go ${forward(c) ? 'forward' : 'back'} in ${zoneCity(zone)} on ${shortDay(c.date)}`
  return forward(c)
    ? `${change}: ${c.local_before} to ${minuteBefore(c.local_after)} doesn't exist, so it can't be booked.`
    : `${change}: ${c.local_after} to ${minuteBefore(c.local_before)} happens twice, so it can't be booked.`
}

interface Props {
  zones: string[]
  from: string
  to: string
  /** Set on an appointment: only changes before it matter, and its time is already right. */
  before?: string
}

/** Says when clocks change in any of the zones between two dates. Silent when they don't. */
export function ClockChangeNotes({ zones, ...rest }: Props) {
  return [...new Set(zones)].map((zone) => <ZoneNote key={zone} zone={zone} {...rest} />)
}

function ZoneNote({ zone, from, to, before }: Omit<Props, 'zones'> & { zone: string }) {
  const changes = useClockChanges(zone, from, to).data ?? []
  return changes
    .filter((c) => !before || c.at <= before)
    .map((c) => (
      <p key={c.at} className="notice info clock-note">
        <span aria-hidden="true">◷</span>
        {before
          ? `Clocks go ${forward(c) ? 'forward' : 'back'} in ${zoneCity(zone)} on ${shortDay(c.date)}, before this appointment. The times shown already include that.`
          : explain(c, zone)}
      </p>
    ))
}
