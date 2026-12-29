# SlotZero

[![CI](https://github.com/devashish588/SlotZero/actions/workflows/ci.yml/badge.svg)](https://github.com/devashish588/SlotZero/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-14875d)](LICENSE)

**Doctor appointments that can't be double-booked, across three time zones.**

A patient in Kolkata books a doctor in London, and each sees the right local time. If fifty people
go for the same slot at once, one gets it and the rest are told straight away.

![Booking an appointment, then racing 20 bookings for one slot](docs/media/demo.gif)

**Live site:** [slot-zero-pied.vercel.app](https://slot-zero-pied.vercel.app) currently runs the
original hackathon version from `master`. This branch is v2, a full rebuild, running as a tested private preview.

> Demo only: every person is fictional. Please don't enter real patient information.

## What it does

**Patients** search doctors by name, specialty or date, book from live open times, and cancel or
move an appointment up to two hours before. They can add it to their calendar.

**Doctors** set split working hours and time off, see their week, and cancel or move a booking with
a reason the patient sees. A change that would clash with a booking is refused, and the clash shown.

**Visitors** press *Try the demo* for a private copy with no sign-up. They can switch between
patient and doctor, and press *Start the race* to send 20 real bookings for one slot.

**Ask SlotZero** is an AI assistant that finds times from a plain sentence. It can only suggest;
nothing changes until the patient confirms. It needs a Claude API key, and has so far been tested
only against a stand-in for Claude.

| Race demo | Doctor's week |
|---|---|
| ![20 bookings, one winner](docs/media/race.png) | ![Doctor's week calendar](docs/media/doctor-calendar.png) |

## How it works

```mermaid
flowchart LR
  B["React app<br/>TypeScript, TanStack Query"] -- "/api/v1, cookie + CSRF token" --> R["FastAPI routes<br/>roles, limits, one transaction each"]
  R --> S["Services<br/>booking, schedule, demo"]
  S --> D["Domain rules<br/>time zones, slots, 2-hour cutoff"]
  S --> P[("PostgreSQL<br/>no-overlap constraint")]
  R --> A["Assistant"]
  A -- "search and suggest" --> C["Claude API"]
  A -- "dry run, always rolled back" --> S
```

What it guarantees, and what checks it:

| Guarantee | How | Test |
|---|---|---|
| No double booking | PostgreSQL exclusion constraint, plus a lock per doctor | 50 simultaneous bookings, and 50 raw inserts that skip the app |
| A retry never books twice | A key per attempt, unique in the database | The same request 10 times at once |
| Correct times when clocks change | Skipped and repeated local times are refused, never guessed | Both clock changes in London and New York |
| Private data stays private | Ownership checked on the server; others get "not found" | Roles, ownership and sandbox tests |
| The assistant can't change a booking | Its changes always roll back | Tests fail if the rollback becomes a commit |

More: [case study](docs/CASE-STUDY.md) · [architecture decisions](docs/adr/README.md) ·
[all documentation](docs/INDEX.md)

## Numbers

Measured on 28 December 2026 on one 4-core machine, except where it says online.

| | |
|---|---|
| Automated tests | 284 backend, 79 frontend, 20 end-to-end (desktop and phone) |
| Backend coverage | 97% |
| Booking, one user at a time | 16 ms p95 |
| Booking online (Vercel and Neon) | 199 ms p95, including internet travel |
| 50 patients, one slot | 1 booked, 49 refused; 355–384 ms p95, above my 300 ms target |
| Lighthouse, phone, sign-in page | Performance 99, accessibility 100, best practices 96 |
| JavaScript on first load | 126 KB compressed |

[How these were measured](docs/verification/V2-LOAD-TEST.md)

## Run it

```bash
docker compose up
```

Open http://localhost:5173 and press *Try the demo*. To run it without Docker, see
[backend/README.md](backend/README.md), then run `npm ci && npm run dev` in `frontend/`.

```text
backend/    FastAPI, SQLAlchemy, Alembic, pytest
frontend/   React, TypeScript, Vite, Vitest, Playwright
docs/       Requirements, decisions, measurements, v1 history
```

## Background

Built for the MedaVida AI SDE Intern challenge. The original entry (FastAPI, Jinja, SQLite) is on
the [`master`](https://github.com/devashish588/SlotZero/tree/master) branch.
[MIT licence](LICENSE).
