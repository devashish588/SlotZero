# 1. Stop double booking with a constraint and a per-doctor lock

**Status:** Accepted, 2026-12-28

## Context

Two requests can both see a slot free and both save. v1 used SQLite triggers, but each serverless instance has its own disk, so there was no single calendar to protect.

## Decision

Confirmed appointments carry a PostgreSQL exclusion constraint on doctor and time range. Every change to a doctor's calendar first takes `pg_advisory_xact_lock(doctor_id)`, then reads everything again before deciding.

## Alternatives

- **Only the lock:** correct until one code path forgets it.
- **Only the constraint:** correct, but simultaneous inserts can deadlock and losers wait about a second.
- **Serializable transactions:** correct, but every caller needs retry code.

## Consequences

The database holds the guarantee and the lock keeps refusals quick. Bookings for one doctor queue; different doctors don't wait for each other. A lock held over 10 seconds gives `503 BUSY`.
