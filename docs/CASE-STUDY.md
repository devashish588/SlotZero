# How I made double booking impossible

**The problem.** Two patients press "Book" on the same slot in the same instant. Both requests
check the calendar, both see it free, and both save. The check was correct each time; the gap
between checking and saving is the bug.

SlotZero began as my MedaVida hackathon entry, on SQLite with triggers. That worked on one
machine, but a serverless host gives each instance its own temporary disk. So two people could be
looking at two different calendars. v2 moves the rule into PostgreSQL, which every instance shares.

## Three layers

**1. The database refuses overlaps.** This constraint is the guarantee:

```sql
EXCLUDE USING gist (doctor_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&)
WHERE (status = 'confirmed')
```

No two confirmed appointments for one doctor can overlap, whatever the application does. The `[)`
range lets 10:00–10:30 sit next to 10:30–11:00. Cancelled rows don't count, so the slot reopens.

**2. A lock per doctor gives a clean answer.** With the constraint alone, simultaneous inserts can
deadlock while waiting for each other. One booking still wins, but the others wait for deadlock
detection. So each request first takes a lock for that doctor, then reads hours, time off and
bookings again before deciding. Changing working hours takes the same lock, so hours can't change
halfway through a booking.

**3. A key per attempt makes retries safe.** The browser sends the same key when it retries, so a
dropped connection can't create a second appointment.

## How I know it works

- 50 patients, each on their own connection, go for one slot: one booking, 49 polite refusals.
- 50 raw inserts skip my code entirely: the database still keeps one.
- When I removed the lock or the constraint, tests failed. That shows they test the real thing.
- Anyone can try it: the demo's "Start the race" button sends 20 real, simultaneous bookings.

## The same idea with an AI assistant

The assistant can search and suggest, but a language model shouldn't be trusted to change a
medical booking. Its "propose" tools run the real booking code inside a transaction that is always
rolled back. Every rule gets checked and nothing is saved. The patient sees a card, and only their
click books. When I changed that rollback to a commit, the tests caught it.

## What I'd say in an interview

- Put the rule where the shared state is. Application checks are for good messages; the database
  is for guarantees.
- Test the failure you fear with real concurrency, not mocks.
- Measure honestly. With 50 people queued on one doctor, the slowest answers took 355–384 ms, over
  my 300 ms target. An ordinary booking takes about 16 ms on the same machine.
