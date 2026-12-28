# SlotZero v2 — Load test: 50 patients, one slot

**What it proves:** when 50 different patients request the same slot at the same moment over HTTP,
exactly one booking is created and the other 49 are told the slot is taken.

## Local run — 2026-12-28

- **Setup:** one uvicorn process and PostgreSQL 16 on the same 4-core machine as the load
  generator. 50 patients, each with their own session, released together.
- **Command:** `python -m scripts.load_test run` (see `backend/scripts/load_test.py`).

| Round | 201 created | 409 SLOT_TAKEN | Other | p50 | p95 | Confirmed rows |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 49 | 0 | 311 ms | 377 ms | 1 |
| 2 | 1 | 49 | 0 | 278 ms | 355 ms | 1 |
| 3 | 1 | 49 | 0 | 301 ms | 384 ms | 1 |

**Latency caveat:** the p95 is **above** the PRD's 300 ms target (F26). This is the worst case by
design: all 50 requests queue on one doctor's lock, and the client shares the CPU with the server.
Ordinary, uncontended latency hasn't been measured yet.

## Deployed run

Not done yet: it needs the Neon database and a Vercel deployment.

## Related automated tests

`backend/tests/concurrency/test_races.py` (runs in CI): the same race through the booking service,
50 raw inserts against the exclusion constraint alone, and one idempotency key sent 10 times.
Without the per-doctor lock, concurrent inserts can also deadlock on the constraint's index
(`40P01`). One row still wins, but losers wait on deadlock detection. The lock avoids that.
