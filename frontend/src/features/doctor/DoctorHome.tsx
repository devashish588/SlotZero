import { useState } from 'react'
import { useAppointments } from '../../api/hooks'
import type { Appointment } from '../../api/types'
import { useAuth } from '../../app/auth-context'
import { EmptyState, ErrorState, PageLoader } from '../../components/States'
import { dayInZone, formatInZone, todayIn, zoneCity } from '../../lib/time'
import { AppointmentPanel } from './AppointmentPanel'

export function DoctorHome() {
  const { me } = useAuth()
  const upcoming = useAppointments('upcoming')
  const zone = me?.user.timezone ?? 'UTC'
  const today = todayIn(zone)
  const [openId, setOpenId] = useState<number | null>(null)
  const items = upcoming.data ?? []
  const todays = items.filter((a) => dayInZone(a.start_at, zone) <= today)
  const later = items.filter((a) => dayInZone(a.start_at, zone) > today)
  const open = items.find((a) => a.id === openId)

  return (
    <>
      <section className="welcome-row">
        <div>
          <h1>
            Good day, Dr. {me?.user.full_name.split(' ').at(-1)}
            <span className="text-accent">.</span>
          </h1>
          <p className="muted">Your bookings, in {zone}.</p>
        </div>
      </section>
      {upcoming.isPending ? (
        <PageLoader label="Loading bookings…" />
      ) : upcoming.isError ? (
        <ErrorState message={upcoming.error.message} onRetry={() => void upcoming.refetch()} />
      ) : (
        <>
          <h2 className="section-title">Today</h2>
          {todays.length ? (
            <Bookings items={todays} zone={zone} onOpen={setOpenId} />
          ) : (
            <EmptyState title="Nothing left today">
              <p>New bookings appear here as patients reserve open times.</p>
            </EmptyState>
          )}
          {later.length > 0 && (
            <>
              <h2 className="section-title later">Coming up</h2>
              <Bookings items={later} zone={zone} onOpen={setOpenId} />
            </>
          )}
        </>
      )}
      {open && <AppointmentPanel key={open.id} appointment={open} zone={zone} onClose={() => setOpenId(null)} />}
    </>
  )
}

function Bookings({ items, zone, onOpen }: { items: Appointment[]; zone: string; onOpen: (id: number) => void }) {
  return (
    <ul className="appointment-list">
      {items.map((a) => (
        <li key={a.id}>
          <button type="button" className="appointment-row" onClick={() => onOpen(a.id)}>
            <span>
              <strong>{formatInZone(a.start_at, zone, 'datetime')}</strong>
              <small>{a.patient.full_name}</small>
            </span>
            <small>
              Patient in {zoneCity(a.patient.timezone)}: {formatInZone(a.start_at, a.patient.timezone, 'time')}
            </small>
          </button>
        </li>
      ))}
    </ul>
  )
}
