import { execFileSync } from 'node:child_process'

const RESET = `
  DELETE FROM appointments; DELETE FROM rate_limits; DELETE FROM blocked_periods;
  DELETE FROM weekly_hours;
  INSERT INTO weekly_hours (doctor_id, weekday, start_local, end_local)
    SELECT user_id, day, s::time, e::time FROM doctors, generate_series(0, 4) day,
      (VALUES ('09:00', '12:00'), ('13:00', '17:00')) AS h (s, e);`

/** Start every run from the seeded state. Only ever point this at a disposable database. */
export default function globalSetup(): void {
  const url = (process.env.E2E_DATABASE_URL ?? 'postgresql+psycopg://postgres@localhost:54329/slotzero').replace(
    '+psycopg',
    '',
  )
  try {
    execFileSync('psql', [url, '-q', '-c', RESET], { stdio: 'ignore' })
  } catch {
    console.warn('e2e: could not reset the database (psql missing or DB not migrated yet)')
  }
}
