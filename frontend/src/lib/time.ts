/** Every time shown in the app goes through here, in an explicit IANA zone (never the browser's). */

type Style = 'datetime' | 'date' | 'time' | 'day'

function parts(iso: string | Date, zone: string): Record<string, string> {
  const format = new Intl.DateTimeFormat('en-GB', {
    timeZone: zone,
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  })
  return Object.fromEntries(format.formatToParts(new Date(iso)).map((p) => [p.type, p.value]))
}

export function formatInZone(iso: string, zone: string, style: Style): string {
  const p = parts(iso, zone)
  const time = `${p.hour}:${p.minute}`
  const day = `${p.weekday} ${p.day} ${p.month}`
  if (style === 'time') return time
  if (style === 'day') return day
  if (style === 'date') return `${day} ${p.year}`
  return `${day}, ${time}`
}

export function dayInZone(instant: string | Date, zone: string): string {
  // en-CA formats as YYYY-MM-DD
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: zone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(instant))
}

export function todayIn(zone: string, now: Date = new Date()): string {
  return dayInZone(now, zone)
}

/** Calendar arithmetic on YYYY-MM-DD, done in UTC so daylight saving can't shift the date. */
export function addDays(isoDate: string, days: number): string {
  const date = new Date(`${isoDate}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

export function formatDay(isoDate: string): string {
  return formatInZone(`${isoDate}T12:00:00Z`, 'UTC', 'date')
}

/** "Sun 28 Mar" for a calendar date. */
export function shortDay(isoDate: string): string {
  return formatInZone(`${isoDate}T12:00:00Z`, 'UTC', 'day')
}

export function isIsoDate(value: string | null): value is string {
  return !!value && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(`${value}T00:00:00Z`))
}

export function zoneCity(zone: string): string {
  return (zone.split('/').pop() ?? zone).replace(/_/g, ' ')
}

/** Minutes after local midnight, for placing things on a calendar. */
export function minutesInZone(iso: string, zone: string): number {
  const [hours = 0, minutes = 0] = formatInZone(iso, zone, 'time').split(':').map(Number)
  return hours * 60 + minutes
}

export function mondayOf(isoDate: string): string {
  const weekday = new Date(`${isoDate}T00:00:00Z`).getUTCDay()
  return addDays(isoDate, -((weekday + 6) % 7))
}

export function minutesBetween(startIso: string, endIso: string): number {
  return Math.round((Date.parse(endIso) - Date.parse(startIso)) / 60_000)
}
