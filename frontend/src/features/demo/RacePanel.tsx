import { useRace } from '../../api/hooks'
import { ErrorState } from '../../components/States'
import { formatInZone } from '../../lib/time'

const OUTCOMES: Record<string, string> = { confirmed: 'Booked', SLOT_TAKEN: 'Slot taken' }

/** Makes the core promise visible: 20 real, simultaneous bookings for one slot. */
export function RacePanel({ doctorId, doctorName, zone }: { doctorId: number; doctorName: string; zone: string }) {
  const race = useRace()
  const result = race.data
  return (
    <section className="card race">
      <h2>Can it be double-booked?</h2>
      <p className="muted">
        Send 20 bookings for {doctorName}'s next open time at the same moment. They use the same booking code
        as you do, each on its own database connection.
      </p>
      {race.error && <ErrorState message={race.error.message} />}
      <button type="button" className="button dark" disabled={race.isPending} onClick={() => race.mutate(doctorId)}>
        {race.isPending ? 'Racing…' : result ? 'Race for the next slot' : 'Start the race'}
      </button>
      {result && (
        <>
          <p className="race-result" role="status" aria-label="Race result">
            <strong>
              {result.confirmed} booked, {result.refused} refused
            </strong>{' '}
            for {formatInZone(result.start_at, zone, 'datetime')} your time.
          </p>
          <ul className="race-grid" aria-label="Attempts" key={result.start_at}>
            {result.attempts.map((a, i) => (
              <li
                key={a.name}
                className={a.outcome === 'confirmed' ? 'won' : undefined}
                style={{ animationDelay: `${i * 35}ms` }}
              >
                <strong>{a.name}</strong>
                <span>{OUTCOMES[a.outcome] ?? 'Refused'}</span>
                <small>{Math.round(a.ms)} ms</small>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
