import { Link } from 'react-router'
import type { ApiError } from '../../api/client'
import { dayInZone, formatInZone, zoneCity } from '../../lib/time'

/** An error, plus links to any bookings that must be moved or cancelled first. */
export function ConflictNotice({ error, zone }: { error: Error; zone: string }) {
  const conflicts = (error as ApiError).conflicts ?? []
  return (
    <div className="notice error" role="alert">
      <span aria-hidden="true">!</span>
      <div className="notice-body">
        {error.message}
        {conflicts.length > 0 && (
          <ul>
            {conflicts.map((c) => (
              <li key={c.id}>
                <Link to={`/doctor/calendar?week=${dayInZone(c.start_at, zone)}&open=${c.id}`}>
                  {c.patient_name}, {formatInZone(c.start_at, zone, 'datetime')} {zoneCity(zone)}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
