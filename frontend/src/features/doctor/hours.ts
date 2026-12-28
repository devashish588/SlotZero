import type { HoursRange } from '../../api/types'

export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
export interface Range {
  start: string
  end: string
}
/** Seven lists of ranges, Monday first; an empty list is a day off. */
export type Days = Range[][]

export function toDays(hours: HoursRange[]): Days {
  const days: Days = WEEKDAYS.map(() => [])
  for (const { weekday, start, end } of hours) days[weekday]?.push({ start, end })
  return days
}

export function fromDays(days: Days): HoursRange[] {
  return days.flatMap((ranges, weekday) => ranges.map((r) => ({ weekday, ...r })))
}

/** Problems by weekday. HH:MM strings compare correctly as text. The server checks again. */
export function problems(days: Days): Record<number, string> {
  const found: Record<number, string> = {}
  days.forEach((ranges, weekday) => {
    const sorted = [...ranges].sort((a, b) => a.start.localeCompare(b.start))
    if (ranges.some((r) => !r.start || !r.end)) found[weekday] = 'Fill in both times.'
    else if (ranges.some((r) => r.end <= r.start)) found[weekday] = 'Each range must end after it starts.'
    else if (sorted.some((r, i) => i > 0 && r.start < sorted[i - 1]!.end))
      found[weekday] = 'These ranges overlap.'
  })
  return found
}
