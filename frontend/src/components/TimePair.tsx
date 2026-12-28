import { formatInZone, zoneCity } from '../lib/time'

/** One instant in the viewer's zone (large) and the other person's zone (small), both labelled. */
export function TimePair({
  iso,
  zone,
  otherZone,
  otherLabel,
}: {
  iso: string
  zone: string
  otherZone: string
  otherLabel: string
}) {
  return (
    <div className="time-pair">
      <strong>{formatInZone(iso, zone, 'datetime')}</strong>
      <span>Your time · {zone}</span>
      {otherZone !== zone && (
        <small>
          {otherLabel}: {formatInZone(iso, otherZone, 'datetime')} {zoneCity(otherZone)}
        </small>
      )}
    </div>
  )
}
