import { execFileSync } from 'node:child_process'

/** Reset login rate-limit counters so repeated local runs start clean (CI uses a fresh DB). */
export default function globalSetup(): void {
  const url = (process.env.E2E_DATABASE_URL ?? 'postgresql+psycopg://postgres@localhost:54329/slotzero').replace(
    '+psycopg',
    '',
  )
  try {
    execFileSync('psql', [url, '-q', '-c', 'DELETE FROM rate_limits'], { stdio: 'ignore' })
  } catch {
    console.warn('e2e: could not reset rate_limits (psql missing or DB not migrated yet)')
  }
}
