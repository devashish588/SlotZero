import { formatInZone, minutesBetween, zoneCity } from '../lib/time'

/** One instant in the viewer's zone (large) and the other person's zone (small), both labelled. */
export function TimePair({
  iso,
  endIso,
  zone,
  otherZone,
  otherLabel,
}: {
  iso: string
  endIso: string
  zone: string
  otherZone: string
  otherLabel: string
}) {
  return (
    <div className="time-pair">
      <strong>{formatInZone(iso, zone, 'datetime')}</strong>
      <span>
        Your time · {zone} · {minutesBetween(iso, endIso)} minutes
      </span>
      {otherZone !== zone && (
        <small>
          {otherLabel}: {formatInZone(iso, otherZone, 'datetime')} {zoneCity(otherZone)}
        </small>
      )}
    </div>
  )
}
