import type { Days, Range } from './hours'
import { WEEKDAYS } from './hours'

/** Only used up to 22:59, so it never passes midnight. */
function anHourAfter(clock: string): string {
  return `${String(Number(clock.slice(0, 2)) + 1).padStart(2, '0')}${clock.slice(2)}`
}

interface Props {
  days: Days
  problems: Record<number, string>
  onChange: (days: Days) => void
}

export function HoursEditor({ days, problems, onChange }: Props) {
  const setDay = (weekday: number, ranges: Range[]) =>
    onChange(days.map((existing, i) => (i === weekday ? ranges : existing)))

  return (
    <div className="hours-editor">
      {days.map((ranges, weekday) => {
        const name = WEEKDAYS[weekday]!
        const last = ranges.at(-1)
        return (
          <fieldset key={name} className="hours-day" aria-label={name}>
            <strong>{name}</strong>
            <div className="hours-ranges">
              {ranges.length === 0 && <span className="muted">Closed</span>}
              {ranges.map((range, i) => {
                const edit = (field: keyof Range) => (value: string) =>
                  setDay(weekday, ranges.map((r, j) => (j === i ? { ...r, [field]: value } : r)))
                return (
                  <div key={i} className="hours-range">
                    {(['start', 'end'] as const).map((field) => (
                      <input
                        key={field}
                        type="time"
                        aria-label={`${name} range ${i + 1} ${field}`}
                        value={range[field]}
                        onChange={(e) => edit(field)(e.target.value)}
                      />
                    ))}
                    <button
                      type="button"
                      className="button outline small"
                      aria-label={`Remove ${name} range ${i + 1}`}
                      onClick={() => setDay(weekday, ranges.filter((_, j) => j !== i))}
                    >
                      Remove
                    </button>
                  </div>
                )
              })}
              {problems[weekday] && <span className="field-error">{problems[weekday]}</span>}
            </div>
            <button
              type="button"
              className="button outline small"
              disabled={!!last && last.end >= '23:00'}
              onClick={() =>
                setDay(weekday, [
                  ...ranges,
                  last?.end ? { start: last.end, end: anHourAfter(last.end) } : { start: '09:00', end: '17:00' },
                ])
              }
            >
              Add hours
            </button>
          </fieldset>
        )
      })}
    </div>
  )
}
