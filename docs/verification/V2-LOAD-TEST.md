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
See the next section for ordinary requests.

## One user at a time — 2026-12-28

Same machine, one request after another over HTTP, in a fresh demo sandbox with six doctors:

| Request | p50 | p95 | Samples |
|---|---:|---:|---:|
| Search doctors | 7 ms | 8 ms | 40 |
| List a day's open times | 6 ms | 7 ms | 100 |
| Book | 14 ms | 16 ms | 28 |

These meet the 300 ms target. They don't include internet travel time, serverless cold starts or
a remote database, so a deployment will be slower.

## Page quality — 2026-12-28

Lighthouse 13.9.1, simulated phone, production build served locally, sign-in page: performance 99,
accessibility 100, best practices 96. First-load JavaScript is 126 KB compressed (target 250 KB).

## Deployed preview — 2026-12-29

Vercel functions and Neon Postgres, both in Ohio. Measured from a cloud machine over the internet,
one request after another; about 60 ms of each request is travel time.

| Request | Functions in Washington DC, p50 / p95 | Moved to Ohio, p50 / p95 (2 runs) | Samples per run |
|---|---:|---:|---:|
| Search doctors | 343 / 382 ms | 118–121 / 134–152 ms | 15 |
| List a day's open times | 348 / 381 ms | 112–121 / 124–161 ms | 15 |
| Book | 651 / 675 ms | 160–167 / 179–199 ms | 10 |

The race demo gave 1 booked and 19 refused in all four API runs, and in the desktop and phone browser tests.
The axe-core accessibility scan passed there too. The 50-patient script hasn't been run online, and
cold starts weren't measured.

## Related automated tests

`backend/tests/concurrency/test_races.py` (runs in CI): the same race through the booking service,
50 raw inserts against the exclusion constraint alone, and one idempotency key sent 10 times.
Without the per-doctor lock, concurrent inserts can also deadlock on the constraint's index
(`40P01`). One row still wins, but losers wait on deadlock detection. The lock avoids that.
