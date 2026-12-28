import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ZONES, type Appointment } from '../../api/types'
import { CalendarLink } from '../../components/CalendarLink'
import { ClockChangeNotes } from '../../components/ClockChangeNotes'
import { countdown } from '../../lib/countdown'
import { dayInZone, formatInZone, todayIn, zoneCity } from '../../lib/time'

function useNow(everyMs: number): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), everyMs)
    return () => window.clearInterval(timer)
  }, [everyMs])
  return now
}

export function NextAppointmentCard({ appointment: a, zone }: { appointment: Appointment; zone: string }) {
  const now = useNow(15_000)
  // Mine first, then the doctor's, then whichever zone is left.
  const zones = [...new Set([zone, a.doctor.timezone, ...ZONES])]
  return (
    <section className="next-card" aria-label="Next appointment">
      <div className="next-top">
        <div>
          <p className="next-label">Next appointment</p>
          <h2>{a.doctor.full_name}</h2>
          <p>{a.doctor.specialization}</p>
        </div>
        <strong className="next-countdown">{countdown(a.start_at, now)}</strong>
      </div>
      <ul className="next-zones">
        {zones.map((z) => (
          <li key={z} className={z === zone ? 'mine' : undefined}>
            <strong>{formatInZone(a.start_at, z, 'time')}</strong>
            <span>
              {formatInZone(a.start_at, z, 'day')}, {zoneCity(z)}
            </span>
            {z === zone ? <small>You</small> : z === a.doctor.timezone && <small>Your doctor</small>}
          </li>
        ))}
      </ul>
      <ClockChangeNotes
        zones={[zone, a.doctor.timezone]}
        from={todayIn(zone)}
        to={dayInZone(a.start_at, zone)}
        before={a.start_at}
      />
      <div className="actions">
        <Link className="button primary" to={`/patient/appointments/${a.id}`}>
          View or change
        </Link>
        <CalendarLink id={a.id} />
      </div>
    </section>
  )
}
