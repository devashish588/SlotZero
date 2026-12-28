import type { CSSProperties } from 'react'
import { useSearchParams } from 'react-router'
import { useCalendar } from '../../api/hooks'
import type { Appointment, CalendarResponse } from '../../api/types'
import { useAuth } from '../../app/auth-context'
import { ClockChangeNotes } from '../../components/ClockChangeNotes'
import { ErrorState, PageLoader } from '../../components/States'
import {
  addDays,
  dayInZone,
  formatDay,
  formatInZone,
  isIsoDate,
  minutesInZone,
  mondayOf,
  todayIn,
} from '../../lib/time'
import { AppointmentPanel } from './AppointmentPanel'

const DAY = 24 * 60

/** The part of an instant range that falls on one local day, in minutes after midnight. */
function clip(startAt: string, endAt: string, day: string, zone: string): [number, number] | null {
  const lastMoment = new Date(Date.parse(endAt) - 1).toISOString()
  const first = dayInZone(startAt, zone)
  const last = dayInZone(lastMoment, zone)
  if (day < first || day > last) return null
  const end = day === last ? minutesInZone(lastMoment, zone) + 1 : DAY
  return [day === first ? minutesInZone(startAt, zone) : 0, end]
}

const toMinutes = (clock: string) => {
  const [h = 0, m = 0] = clock.split(':').map(Number)
  return h * 60 + m
}

/** Whole hours that cover opening hours and every booking, so nothing is off-screen. */
function visibleHours(data: CalendarResponse, days: string[], zone: string): [number, number] {
  const spans = data.hours.map((r) => [toMinutes(r.start), toMinutes(r.end)])
  for (const day of days)
    for (const a of data.appointments) {
      const span = clip(a.start_at, a.end_at, day, zone)
      if (span) spans.push(span)
    }
  if (spans.length === 0) return [9, 17]
  return [
    Math.floor(Math.min(...spans.map((s) => s[0]!)) / 60),
    Math.ceil(Math.max(...spans.map((s) => s[1]!)) / 60),
  ]
}

export function CalendarPage() {
  const zone = useAuth().me?.user.timezone ?? 'UTC'
  const [params, setParams] = useSearchParams()
  const today = todayIn(zone)
  const requested = params.get('week')
  const monday = mondayOf(isIsoDate(requested) ? requested : today)
  const days = Array.from({ length: 7 }, (_, i) => addDays(monday, i))
  const calendar = useCalendar(monday, addDays(monday, 6))
  const goTo = (week: string) => setParams({ week }, { replace: true })
  const openId = Number(params.get('open'))
  const open = calendar.data?.appointments.find((a) => a.id === openId)
  const setOpen = (id: number | null) =>
    setParams(id === null ? { week: monday } : { week: monday, open: String(id) }, { replace: true })

  return (
    <>
      <section className="welcome-row">
        <div>
          <h1>Calendar</h1>
          <p className="muted">
            {formatDay(monday)} to {formatDay(addDays(monday, 6))}, in {zone}.
          </p>
        </div>
        <div className="actions">
          <button type="button" className="button outline small" onClick={() => goTo(addDays(monday, -7))}>
            ← Previous
          </button>
          <button type="button" className="button outline small" onClick={() => goTo(today)}>
            This week
          </button>
          <button type="button" className="button outline small" onClick={() => goTo(addDays(monday, 7))}>
            Next →
          </button>
        </div>
      </section>
      <ClockChangeNotes zones={[zone]} from={monday} to={addDays(monday, 6)} />
      {calendar.isPending ? (
        <PageLoader label="Loading calendar…" />
      ) : calendar.isError ? (
        <ErrorState message={calendar.error.message} onRetry={() => void calendar.refetch()} />
      ) : (
        <Week data={calendar.data} days={days} zone={zone} today={today} onOpen={(a) => setOpen(a.id)} />
      )}
      {open && <AppointmentPanel key={open.id} appointment={open} zone={zone} onClose={() => setOpen(null)} />}
    </>
  )
}

function Week({
  data,
  days,
  zone,
  today,
  onOpen,
}: {
  data: CalendarResponse
  days: string[]
  zone: string
  today: string
  onOpen: (appointment: Appointment) => void
}) {
  const [from, to] = visibleHours(data, days, zone)
  const total = (to - from) * 60
  const place = ([start, end]: [number, number]) => {
    const top = Math.max(0, start - from * 60)
    const bottom = Math.min(total, end - from * 60)
    return { top: `${(top / total) * 100}%`, height: `${(Math.max(0, bottom - top) / total) * 100}%` }
  }

  return (
    <div className="week" style={{ '--hours': to - from } as CSSProperties}>
      <div className="week-hours" aria-hidden="true">
        {Array.from({ length: to - from }, (_, i) => (
          <span key={i}>{String(from + i).padStart(2, '0')}:00</span>
        ))}
      </div>
      {days.map((day, weekday) => {
        const on = <T extends { start_at: string; end_at: string }>(items: T[]) =>
          items.flatMap((item) => {
            const span = clip(item.start_at, item.end_at, day, zone)
            return span ? [{ item, span }] : []
          })
        const blocks = on(data.blocks)
        const bookings = on(data.appointments)
        const open = data.hours.filter((r) => r.weekday === weekday)
        return (
          <div key={day} className="week-day" role="group" aria-label={formatDay(day)}>
            <h2 className={day === today ? 'today' : undefined} aria-current={day === today ? 'date' : undefined}>
              {formatInZone(`${day}T12:00:00Z`, 'UTC', 'day')}
            </h2>
            <div className="week-track">
              {open.map((r) => (
                <span key={r.start} className="week-open" style={place([toMinutes(r.start), toMinutes(r.end)])} />
              ))}
              {blocks.map(({ item, span }) => (
                <span key={`b${item.id}`} className="week-block" style={place(span)}>
                  {item.label}
                </span>
              ))}
              {bookings.map(({ item, span }) => (
                <button
                  key={item.id}
                  type="button"
                  className="week-booking"
                  style={place(span)}
                  onClick={() => onOpen(item)}
                >
                  <strong>{formatInZone(item.start_at, zone, 'time')}</strong> {item.patient.full_name}
                </button>
              ))}
            </div>
            {bookings.length === 0 && blocks.length === 0 && (
              <p className="week-empty muted">{open.length ? 'No bookings' : 'Closed'}</p>
            )}
          </div>
        )
      })}
    </div>
  )
}
