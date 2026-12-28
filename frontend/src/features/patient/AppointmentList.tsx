import { Link } from 'react-router'
import type { Appointment } from '../../api/types'
import { StatusPill } from '../../components/StatusPill'
import { formatInZone } from '../../lib/time'

export function AppointmentList({ items, zone }: { items: Appointment[]; zone: string }) {
  return (
    <ul className="appointment-list">
      {items.map((a) => (
        <li key={a.id}>
          <Link className="appointment-row" to={`/patient/appointments/${a.id}`}>
            <span>
              <strong>{formatInZone(a.start_at, zone, 'datetime')}</strong>
              <small>
                {a.doctor.full_name} · {a.doctor.specialization}
              </small>
            </span>
            <StatusPill status={a.status} />
          </Link>
        </li>
      ))}
    </ul>
  )
}
