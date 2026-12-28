import { execFileSync } from 'node:child_process'

/** Clear bookings and rate limits so every run starts clean. Only ever points at a test database. */
export default function globalSetup(): void {
  const url = (process.env.E2E_DATABASE_URL ?? 'postgresql+psycopg://postgres@localhost:54329/slotzero').replace(
    '+psycopg',
    '',
  )
  try {
    execFileSync('psql', [url, '-q', '-c', 'DELETE FROM appointments; DELETE FROM rate_limits'], { stdio: 'ignore' })
  } catch {
    console.warn('e2e: could not reset the database (psql missing or DB not migrated yet)')
  }
}
