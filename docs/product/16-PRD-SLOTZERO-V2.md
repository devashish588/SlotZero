# SlotZero v2 — Product Requirements and Design (PRD)

**Status:** Approved for build by the user, 2026-12-28 (React frontend; all ★ features; AI assistant added) · branch `claude/bold-dijkstra-gowr0u`
**Label:** *Planned — not implemented.* This document describes intended v2 behaviour.
Documents 01–15 still describe the v1 MVP that runs today.

---

## 1. Why v2

SlotZero v1 was built during the MedaVida hackathon. It implements every rule in the
participant brief and passes 175 automated tests, but two things hold it back:

- **The live site can't keep the core promise.** On Vercel, v1 stores its SQLite
  database in temporary storage (`slotzero-mvp/app.py:37`). Each serverless instance
  gets its own private, short-lived copy. Working hours and bookings can vanish when an
  instance recycles, and two patients routed to different instances can both book the
  same slot, which breaks the brief's main rule.
- **It doesn't look production-ready.** The whole backend is one 1,062-line `app.py`,
  with no JSON API, no migrations, no CI and no container setup.

v2 rebuilds SlotZero as a portfolio project for SDE / AI SDE internship applications.
The story it has to support in an interview:

> Double-booking is impossible. The database enforces it, a test proves it with 50
> simultaneous requests, and every time is correct across three time zones and
> daylight-saving changes.

### 1.1 Who it is for

1. **Recruiters and interviewers** who open the live link for about two minutes. They must
   be able to sign in as a doctor or a patient in one click and see a booking work.
2. **Engineers reading the repository.** The architecture, tests, CI and README must hold
   up to a close read.
3. **The brief's personas** stay as the demo cast: Dr. Meera (London), Dr. Alex
   (New York), Asha (Kolkata) and Sam (New York).

### 1.2 What success looks like

- **S1.** On the live URL, one click signs in as any demo persona. A booking made as Asha
  appears on Dr. Meera's calendar at the correct local time.
- **S2.** 50 simultaneous requests for one slot produce exactly 1 booking. This is proven
  in CI against Postgres and once against the deployed stack, with the numbers in the
  README.
- **S3.** Every brief rule (sections 02–05) maps to code and to a passing test in the
  traceability matrix.
- **S4.** CI passes on every push: lint, types, unit, integration, concurrency, frontend
  tests, build and an end-to-end smoke test.
- **S5.** The README has an architecture diagram, the guarantees, a one-command local
  run, test numbers and screenshots.

---

## 2. Goals, non-goals, anti-goals

### Goals

- **G1** Keep every brief rule working (§9).
- **G2** Enforce "no overlapping bookings" in the database on the deployed site, using a
  PostgreSQL exclusion constraint.
- **G3** A layered FastAPI backend with a versioned JSON API and OpenAPI docs.
- **G4** A React + TypeScript single-page frontend that keeps v1's navy-and-mint look.
- **G5** The new features in §5.
- **G6** Engineering hygiene: migrations, CI, Docker Compose, typed code on both sides.

### Non-goals for v2

- Payments, video consultations, medical records, chat, multi-clinic tenancy, admin portal.
- Native mobile apps (responsive web only).
- Google Calendar OAuth sync from the unmerged `codex/narrated-workflow-pitch` branch. The
  `.ics` download replaces it.
- Email or SMS delivery and scheduled reminders. Vercel's free plan runs scheduled jobs at
  most once a day, and sending real email to any address needs a verified domain.
- An assistant that acts on its own. The AI assistant (F17) only proposes bookings and
  changes; a person always confirms.
- Everything in §11.

### Anti-goals (these make v2 a failure even if it "works")

- A regression of any brief guarantee during the rewrite: a double booking, a patient
  seeing another patient's data, or a wrong local time.
- Changing the judged hackathon submission. `master` and the production deployment stay
  untouched until the user decides to switch.
- Features that are flaky in a live demo.
- Real personal data or committed secrets.
- Overengineering. No new dependency without a stated reason.

---

## 3. Constraints

- **Brief rules are fixed.** The rules are restated, numbered as in the brief, in
  [00-CHALLENGE-BRIEF.md](00-CHALLENGE-BRIEF.md). Exactly `Asia/Kolkata`, `Europe/London` and
  `America/New_York`. Durations of 15, 30 and 60 minutes. Patients cancel at least 2 hours
  before the start. Instants stored as UTC. IANA zones only, never fixed offsets.
  Nonexistent local times are rejected.
- **Free hosting.** Vercel Hobby plus Neon Postgres on the free tier. Serverless means no
  long-lived connections (no WebSockets or SSE) and scheduled jobs at most once a day.
- **Runtimes.** Python 3.12 or newer (match what Vercel's Python runtime supports; confirm
  during the deployment slice), Node 22 LTS, PostgreSQL 16 or newer with `btree_gist`
  (Neon supports it).
- **Code freeze.** All work happens on `claude/bold-dijkstra-gowr0u`. Switching production
  is a separate, explicit user decision.
- **AGENTS.md rules.** Vertical slices, tests before commit, the Brain (`docs/`) updated
  with every meaningful change, honest reporting.

---

## 4. Approaches considered

### 4.1 Frontend (the user chose B on 2026-12-28)

| | Approach | Trade-off |
|---|---|---|
| A | Keep the server-rendered Jinja pages and add a JSON API beside them | Least rework; the resume reads backend-only |
| **B** | **React + TypeScript SPA on top of the JSON API** | **Full-stack; all 7 pages are rebuilt and page-level tests rewritten** |
| C | Next.js full-stack with a TypeScript backend | Throws away the Python scheduling engine and its tests; dropped |

### 4.2 Hosting (builder's call, recorded here)

| | Approach | Trade-off |
|---|---|---|
| **H1** | **One Vercel project using Vercel Services. `frontend/` (Vite) and `backend/` (FastAPI) are routed by `vercel.json` rewrites (`/api/*` to the backend). Neon Postgres.** | Free. One domain, so cookie sessions need no CORS. Preview deploys for every branch. Serverless, so live updates use polling. Services is in beta. |
| H2 | Vercel for the frontend; Render, Railway or Fly for the backend | Allows SSE and WebSockets, but needs cross-domain cookies and CORS. Free tiers sleep (about 50 s cold start) or cost money. |

H1 chosen. If Services misbehaves, the fallback is the classic `api/` Python function with
rewrites, which keeps the same single domain.

### 4.3 Live slot updates

Polling (TanStack Query `refetchInterval`) is chosen over SSE or WebSockets because H1 is
serverless. Correctness never depends on how fresh the screen is: the server re-checks
every booking.

---

## 5. Scope: features and acceptance criteria

Feature numbers match the list discussed on 2026-12-28.

### Foundation

**F1. PostgreSQL, exclusion constraint and migrations**
- `appointments` carries
  `EXCLUDE USING gist (doctor_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status = 'confirmed')`.
  Adjacent appointments (10:00–10:30 and 10:30–11:00) are allowed.
- Every write that touches one doctor's calendar (book, reschedule, cancel, hours change,
  block add) first takes `pg_advisory_xact_lock(doctor_id)`. This stops a slot check and an
  insert from interleaving with a schedule change. The constraint is the last line of
  defence.
- Alembic migrations. `alembic upgrade head` creates everything from an empty database.
- **AC:** inserting an overlapping confirmed appointment directly in SQL fails with
  SQLSTATE `23P01`.

**F2. Layered backend**
- A pure domain module with no database or HTTP code. It holds slot generation, overlap
  checks, strict local-to-UTC conversion, schedule validation and policies such as the
  cutoffs, and it is unit-tested on its own.
- Routers own the transaction boundary (`unit_of_work`); services hold the SQL, only flush,
  and never commit; there is no separate repositories layer. (Amended 2026-12-28, ADR-018.)
- **AC:** the domain package imports nothing from FastAPI or SQLAlchemy.

**F3. Versioned JSON API**
- Every endpoint lives under `/api/v1`. FastAPI's generated OpenAPI docs are at `/api/docs`.
- One error shape everywhere: `{"error": {"code": "SLOT_TAKEN", "message": "<plain language>"}}`,
  with the correct status code (400, 401, 403, 404, 409 or 422).
- Two booking-conflict codes, never mixed up:
  - `SLOT_TAKEN`: a confirmed appointment already holds some of the requested time. It
    doesn't matter whether the slot check finds it or the exclusion constraint does.
  - `SLOT_UNAVAILABLE`: the time was never offered (outside working hours, blocked, in the
    past, or not on the slot grid).
- TypeScript types are generated from the OpenAPI schema (`openapi-typescript`), so the
  frontend can't drift from the API.

**F4. Concurrency proof**
- **Full-path test:** 50 threads, each with its own database connection and its own
  patient, request the same slot through the booking service. Result: exactly 1 success,
  49 `SLOT_TAKEN` responses and 1 confirmed row. This proves the lock and the re-check.
- **Database-only test:** 50 threads insert the same overlapping appointment directly in
  SQL, skipping the lock and the slot check. Result: exactly 1 row, and 49 failures
  (`23P01`, or `40P01` when the unserialized inserts deadlock on the constraint's index). This proves the database guarantee holds even if application code is wrong.
- **Idempotency test:** the same idempotency key sent 10 times at once. Result: 1
  appointment.
- `backend/scripts/load_test.py` sends asynchronous HTTP requests to any base URL from 50
  seeded load-test patients. It prints successes, conflicts and p50/p95 latency. It runs
  once locally and once against the preview deployment, and both results are recorded in
  the docs and README.

**F5. CI and Docker**
- GitHub Actions on every push and pull request:
  - Backend: ruff lint and format check, mypy, and pytest with coverage against a Postgres
    service container.
  - Frontend: eslint, `tsc --noEmit`, vitest and `vite build`.
  - End-to-end smoke test: Playwright against the running stack.
- `docker compose up` starts Postgres, the backend (migrate and seed automatically) and the
  frontend dev server.
- The README shows a CI status badge.

### Doctor

**F7. Week calendar**
- A 7-day grid in the doctor's zone. Working hours are shaded, appointments appear as cards
  (patient name and time) and blocked periods are hatched. Previous week, next week and
  "today" controls.
- At phone width it switches to a day list with today's bookings first (brief §04.8).
- Clicking an appointment opens a detail panel. It shows the patient, the time in both the
  doctor's and the patient's zones, the history, and cancel and reschedule actions.

**F8. Visual weekly-hours editor**
- For each weekday: a "closed" toggle and one or more start–end ranges that can be added or
  removed. Also the duration (15, 30 or 60) and the timezone (one of the three allowed).
  This replaces v1's text box.
- The client checks that each end is after its start and that ranges don't overlap. The
  server checks everything again.
- Saving hours that would exclude a future confirmed appointment returns 409 with the
  affected appointments and links to them. This keeps v1's rule that bookings never
  silently disappear.
- The editor on `codex/narrated-workflow-pitch` is a design reference only; it is rebuilt
  in React.

**F9. Doctor cancels or reschedules a booking**
- A doctor can cancel any future confirmed appointment on their own calendar. A reason of
  3–300 characters is required. There is no 2-hour cutoff for doctors.
- A doctor can move an appointment to another open slot on their own calendar, with the
  same atomic rules as a patient reschedule. A reason is required.
- The patient gets an in-app notification with the reason, and the history records who did
  it and why.
- When a new blocked period overlaps bookings, the 409 response lists them so the doctor
  can cancel or move them first.

### Patient

**F12. Next-appointment card**
- At the top of the patient home page: the doctor, the specialization and a countdown (for
  example "in 2 days, 4 h").
- The instant is shown in all three supported zones. The patient's own zone is emphasized
  and the doctor's zone is labelled.
- Actions: reschedule, cancel, add to calendar. When there is no appointment, the card links
  to finding a doctor.

**F13. Live slots**
- The booking page refetches slots every 5 seconds while it is visible, and again when the
  window regains focus. A slot someone else has taken disappears.
- If a booking returns `SLOT_TAKEN`, the page says "Someone just booked that time. Here are
  the remaining slots." and refreshes the list. It never reveals who took the slot.

**F16. Add to calendar**
- `GET /api/v1/appointments/{id}/calendar.ics` is available only to that appointment's
  patient or doctor, and only while the appointment is confirmed.
- The file has UTC `DTSTART` and `DTEND`, a stable `UID`, and the title "Appointment with
  Dr. X". The doctor's copy names the patient instead.

### Shared

**F19. Notification bell**
- Each notification is created in the same transaction as its event, for the other party:
  - A patient books, cancels or reschedules: the doctor is notified.
  - A doctor cancels or reschedules: the patient is notified.
- The bell shows an unread count. Its panel lists the latest 30, and items can be marked
  read one at a time or all at once (stored on the server). It polls every 15 seconds while
  the tab is visible.
- Email delivery is out of scope (§2).

### Carried over from v1 (must keep working)

- Patient registration (patient role only). Doctors are provisioned by the seed script or
  the CLI.
- Login and logout, sessions, and role separation enforced on the server.
- Doctor search with filters for name, specialization and availability on a date.
- Slot generation from working hours, blocked periods and bookings. A slot must fit inside
  working hours, and past slots are hidden.
- Booking (idempotent). Patient cancellation at least 2 hours before the start.
  Rescheduling: the v1 assumption of the same 2-hour cutoff is kept, and a failed
  reschedule leaves the original untouched.
- Adding and removing blocked periods. A block that overlaps bookings is rejected.
- Patients and doctors can change their own timezone (to one of the three).
- Appointment history (who booked, cancelled or rescheduled, and when), visible only to
  that appointment's patient and doctor.
- Strict DST handling. Nonexistent and ambiguous local times are rejected with plain
  messages, and slots that fall in a gap are skipped.

### AI booking assistant

**F17. "Ask SlotZero" assistant (patients)**
- A chat panel on patient pages. A patient types something like "a GP next Tuesday morning,
  my time" or "move my appointment with Dr. Meera to Friday afternoon".
- **It proposes; the patient confirms.** The model can search and read, but it cannot book,
  cancel or reschedule. For a change, it returns a proposal. The UI shows it as a card (in
  the patient's zone, with the doctor's zone too), and only the patient's click sends the
  normal booking, cancel or reschedule request, with all its usual checks and an
  idempotency key.
- **Tools** run on the server with the patient's own permissions, through the same
  services as the rest of the API:
  - `search_doctors(name?, specialization?, available_on?)`
  - `get_open_slots(doctor_id, date)`
  - `list_my_appointments(when)`
  - `propose_booking(doctor_id, start_at)`
  - `propose_cancel(appointment_id)`
  - `propose_reschedule(appointment_id, new_start_at)`

  Each proposal tool re-checks that the slot is open or the change is allowed before
  returning the proposal. Dates the model passes are interpreted in the patient's zone and
  validated by the server.
- **Conversations are stored on the server** (`assistant_conversations`, owner-only), and
  the client sends only the new message. This keeps the history append-only, as the API
  requires, and stops a client from forging tool results.
- **Model and API (the project's `claude-api` reference, 2026-12-28):**
  - Model `claude-opus-5-6` through the official `anthropic` Python SDK on the Messages
    API.
  - A manual tool loop hosted in the backend, capped at 8 model calls per message.
    Managed Agents is the default for Claude agents, but this one needs human confirmation
    before any change and runs inside the app's own authorization, which favours the
    Messages API.
  - Adaptive thinking (the default; it can't be turned off on this model) and
    `output_config.effort` set explicitly, starting at `medium`.
  - Strict tool schemas and `tool_choice: auto`.
  - Server-side refusal fallbacks (`fallbacks: "default"` with the
    `server-side-fallback-2026-07-01` beta).
  - Responses that stop with `refusal` or `schema_enforcement_failed` are handled, and their
    tool calls are not run.
  - Prompt caching on the stable system prompt and tools. Volatile context (current time,
    the patient's zone) goes after the cache breakpoint.
  - Claude Opus 5.6 requires the account's 30-day data retention. To spend less, the user
    can name a cheaper model.
- **Guardrails:**
  - 20 messages per patient per hour and a global daily cap, both configurable.
  - If `ANTHROPIC_API_KEY` is missing, the panel shows "Assistant unavailable" and nothing
    else changes.
  - The panel notes that messages are processed by Anthropic's Claude and warns not to enter
    real health information.
- **Tests:** the loop, the tools, the authorization scope and the proposal flow are tested
  with a fake Anthropic client in CI. A short scripted check of about 10 requests against
  the real API runs only with the user's approval, because it spends money.

### Demo experience

**F27. Private demo copy for each visitor**
- The login page shows four "Try as …" buttons (Meera, Alex, Asha, Sam). The first click
  creates a **sandbox** for this visitor: a private copy of the four personas plus four
  more fictional doctors across the three zones and several specializations, all with
  editable default weekly hours. Later clicks reuse the same sandbox, so the visitor can
  switch between doctor and patient and see the same bookings.
- A patient can only see and book doctors in their own sandbox. Registered users (no
  sandbox) see the global seeded doctors. Everything else is already scoped by ownership.
- Sandbox users have no usable password; the only way in is the "Try as" endpoint. The
  sandbox is identified by a random token in its own cookie, stored hashed.
- Sandboxes expire after 24 hours. Expired ones are deleted (cascading) when new sandboxes
  are created, so no scheduled job is needed. Sandbox creation is rate-limited per IP.
- No appointments are seeded, and slots are always generated. v1 deliberately seeded no
  working hours; v2 seeds editable defaults so a visitor can book immediately.
- `backend/scripts/reset_demo.py` resets the global (non-sandbox) data. It is for the
  operator only and is not exposed over HTTP.

**F20. Race demo**
- In a sandbox, a "Race test" panel on a doctor's page says "Fire 20 simultaneous bookings
  at this doctor's next open slot."
- The server takes the next open slot and gets 20 race-bot patients (created once per
  sandbox). It runs 20 concurrent attempts through the **real booking service**, each on
  its own database connection.
- The result is an animated list: 1 confirmed and 19 `SLOT_TAKEN`, with timings. The
  winning booking stays on the doctor's calendar in that sandbox.
- Rate-limited to 5 runs per sandbox per hour.

**F23. Demo banner (carried over from v1)**
- Every page shows a slim "Demo: fictional data only, do not enter real patient
  information" banner.

### Time zones made visible

**F21. Clock-change days**
- A pure domain function lists the daylight-saving transitions for a zone between two
  instants.
- The doctor's week calendar marks transition days with a banner, for example: "Clocks go
  forward at 01:00 GMT to 02:00 BST. 01:00–01:59 doesn't exist, so no slots then."
- The booking page shows a note when the chosen date has a transition in the doctor's or
  the patient's zone.
- The next-appointment card notes when either zone changes its clocks before the
  appointment ("the time shown already accounts for it").
- Rejection messages for a nonexistent or ambiguous local time name the transition.

### Protection and quality

**F22. Basic protection for a public site**
- Rate limits are stored in Postgres, because serverless instances share no memory:
  - Login: per IP and email.
  - Registration and sandbox creation: per IP.
  - Assistant: per user, plus a global daily cap.
  - Race demo: per sandbox.

  Going over a limit returns 429 with a plain message.
- Security headers on every response: a Content Security Policy (scripts from the same
  origin only), `frame-ancestors 'none'`, HSTS, `nosniff` and `Referrer-Policy`.
- CI runs `pip-audit` and `npm audit --audit-level=high`. Dependabot watches pip, npm and
  GitHub Actions weekly.

**F24. Controllable clock**
- All backend code reads the time through one clock dependency. Tests set it to fixed
  moments to check the 2-hour cutoff, the "past" rules and DST dates; real dates passing
  never breaks a test.
- Frontend unit tests use Vitest fake timers. End-to-end tests use Playwright's clock
  control.

**F25. Resume packaging**
- README:
  - The problem and the live link.
  - A demo GIF and screenshots.
  - The feature list and an architecture diagram (Mermaid).
  - The guarantees, with test numbers.
  - The tech stack and a one-command local run.
- Decision records in `docs/adr/`:
  - The exclusion constraint plus the advisory lock.
  - React SPA over the JSON API.
  - Vercel Services on one domain.
  - Polling instead of WebSockets.
  - Private demo sandboxes.
  - "The assistant proposes, the person confirms."
- `docs/CASE-STUDY.md`: a one-page "How I made double booking impossible" for the resume and
  LinkedIn.
- `LICENSE` (MIT).

**F26. Numbers for the resume**
- Targets, measured and recorded in the README:
  - A mobile Lighthouse score of at least 90 for performance, accessibility and best
    practices.
  - Server-side p95 under 300 ms for slot listing and booking in the load test (cold starts
    excluded).
  - At most 250 KB of initial gzipped JavaScript.
  - Test counts and backend coverage.

### Other builder's calls that change behaviour

- **Patient-facing dates use the patient's local date everywhere.** v1 mixed this: the
  dashboard filter used the patient's date and the doctor page used the doctor's date. v2
  lists slots in patient time, with the doctor's time shown second.

---

## 6. Architecture

### 6.1 Repository layout

```text
backend/
  pyproject.toml            # dependencies; ruff, mypy, pytest config
  alembic.ini
  migrations/
  app/
    main.py                 # app factory; mounts /api/v1 routers
    core/                   # config (env), security (hashing, sessions, CSRF), errors
    domain/                 # pure scheduling and time-zone logic, policies
    db/                     # engine/session, transaction and advisory-lock helpers, models
    repositories/           # SQL per aggregate
    services/               # auth, booking, schedule, calendar, notifications, ics
    api/v1/                 # routers
    schemas/                # Pydantic request/response models
  scripts/                  # seed.py, reset_demo.py, create_doctor.py, load_test.py
  tests/
    unit/  integration/  concurrency/
frontend/
  package.json  vite.config.ts  tsconfig.json  eslint config
  src/
    api/                    # fetch client, generated OpenAPI types, query hooks
    app/                    # router, providers, auth guard, layout (sidebar, top bar)
    features/{auth,patient,doctor,notifications}/
    components/             # buttons, cards, dialogs, toasts, empty/error/loading states
    lib/time.ts             # Intl formatting in a given IANA zone
    styles/                 # tokens and ported v1 CSS
  tests/                    # vitest
  e2e/                      # Playwright
docker-compose.yml
vercel.json                 # services and rewrites
.github/workflows/ci.yml
docs/                       # Brain, updated as v2 lands
slotzero-mvp/               # v1; removed at parity (it stays in git history and the tag)
```

### 6.2 Data model (Postgres)

| Table | Key columns and rules |
|---|---|
| `sandboxes` | id (uuid), token_hash, created_at, expires_at |
| `users` | id, full_name, email (unique, case-insensitive), password_hash (unusable marker for sandbox users), role (`doctor`/`patient`), timezone (CHECK: one of the three zones), sandbox_id (nullable FK, ON DELETE CASCADE), created_at |
| `doctors` | user_id (PK, FK), specialization, bio, consultation_minutes (CHECK: 15, 30 or 60) |
| `weekly_hours` | id, doctor_id, weekday 0–6, start_local `time`, end_local `time`, CHECK start < end; the service rejects overlaps within a day |
| `blocked_periods` | id, doctor_id, start_at, end_at (`timestamptz`), label, created_at, CHECK start < end |
| `appointments` | id, doctor_id, patient_id, start_at, end_at (`timestamptz`), status (`confirmed`/`cancelled`), idempotency_key, cancel_reason, cancelled_by, created_at, updated_at; UNIQUE(patient_id, idempotency_key); exclusion constraint (F1) |
| `appointment_events` | id, appointment_id, actor_id, action (`booked`/`cancelled`/`rescheduled`), old_start_at, new_start_at, reason, created_at |
| `notifications` | id, user_id, appointment_id, kind, message, created_at, read_at |
| `sessions` | token_hash (PK), user_id, csrf_token, expires_at |
| `rate_limits` | key, window_start, count; PK (key, window_start); upserted atomically |
| `assistant_conversations` | id, user_id, messages (`jsonb`, raw API content blocks, append-only), created_at, updated_at |
| `assistant_proposals` | id, conversation_id, user_id, kind (`book`/`cancel`/`reschedule`), payload, status, created_at |

All instants are `timestamptz` values in UTC. Weekly hours are wall-clock times in the
doctor's zone. Every foreign-key chain from `users` cascades on delete, so deleting a
sandbox removes everything in it. Global users are never deleted.

### 6.3 Booking transaction (the core)

1. Validate the input: the start must be an exact UTC instant, and the idempotency key must
   be 1–100 characters (the client generates it once per booking attempt and reuses it on
   retry).
2. Begin the transaction and take `pg_advisory_xact_lock(doctor_id)`.
3. If `(patient, idempotency_key)` already exists: with the same doctor and start, return
   that appointment (200, "already confirmed"); otherwise return 409
   `IDEMPOTENCY_KEY_REUSED`.
4. If a confirmed appointment overlaps the requested time, return 409 `SLOT_TAKEN`.
   Otherwise regenerate the doctor's open slots for that doctor-local day. The requested
   start must match one of them; otherwise return 409 `SLOT_UNAVAILABLE`. Transactions use
   Postgres's default isolation (READ COMMITTED). The advisory lock guarantees each waiting
   transaction sees the previous winner's committed row when it runs this step.
5. Insert the appointment, the event and the doctor's notification, then commit.
6. Map `23P01` (exclusion) to 409 `SLOT_TAKEN`. On `23505` from the idempotency
   constraint, re-read and return the existing appointment.

**Reschedule** follows the same steps. It leaves the appointment itself out of the busy
time and updates it in place. Any failure leaves the original untouched.

### 6.4 Auth and security

- Server-side sessions are stored in Postgres. The opaque token lives in an
  `HttpOnly; Secure; SameSite=Lax` cookie (`Secure` is off only on localhost). Sessions
  expire after 7 days.
- CSRF: every mutating request must send an `X-CSRF-Token` header that matches the
  session's token, which comes from `GET /api/v1/auth/me`.
- Every endpoint checks role and ownership on the server. An appointment the caller doesn't
  own returns 404, so its existence isn't revealed.
- Passwords use scrypt from the standard library, as in v1. No CORS in production (same
  origin); during development the Vite proxy forwards API calls.
- No real data. The demo passwords are documented as public sandbox credentials.

### 6.5 Frontend

- Vite, React, TypeScript (strict), React Router and TanStack Query (caching, polling,
  retries). No UI kit: components are hand-built on tokens ported from v1's CSS (navy
  `#101b2d`, mint and green accents, DM Sans and Manrope).
- Every time is formatted with `Intl.DateTimeFormat` in the **user's profile timezone**, not
  the browser's, and always labelled with the zone name.
- Every data view has loading (skeleton), empty and error-with-retry states. Every
  destructive action has a confirm dialog. Every result gets a plain-language toast (brief
  §04.7).
- Responsive down to 360 px. The patient sees the next appointment first; the doctor sees
  today's bookings first.
- Accessibility: everything reachable by keyboard, visible focus, `aria-live` toasts and
  WCAG AA contrast.

### 6.6 Indicative API

Endpoint names may be refined; the behaviour is fixed. Every endpoint is under `/api/v1`
except health.

| Method and path | Who | Purpose |
|---|---|---|
| `POST /auth/register` | public | Create a patient account |
| `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` | — | Session, CSRF token, profile |
| `PATCH /me` | any | Change own timezone |
| `GET /doctors?name&specialization&available_on` | patient | Search, with next available slot and slot count |
| `GET /doctors/{id}`, `GET /doctors/{id}/slots?date` | patient; doctor for own calendar (may exclude one appointment when rescheduling) | Profile; open slots |
| `POST /appointments` | patient | Book (idempotent) |
| `GET /appointments?when=upcoming\|past` | patient, doctor | Own appointments |
| `GET /appointments/{id}`, `/history`, `/calendar.ics` | that appointment's patient or doctor | Detail, audit, `.ics` file |
| `POST /appointments/{id}/cancel`, `/reschedule` | owning patient (cutoff) or owning doctor (reason) | Change an appointment |
| `GET`/`PUT /doctor/settings` | doctor | Weekly hours, duration, timezone |
| `GET`/`POST`/`DELETE /doctor/blocks` | doctor | Blocked periods |
| `GET /doctor/calendar?from&to` | doctor | Week-view data |
| `GET /notifications`, `POST /notifications/read` | any | Notification bell |
| `POST /demo/sessions` | public (rate-limited) | "Try as" a persona: create or reuse the visitor's sandbox and sign in |
| `POST /demo/race` | sandbox users (rate-limited) | Run the race demo on a doctor in the caller's sandbox |
| `POST /assistant/messages` | patient (rate-limited) | Send a message; returns the reply and any proposals |
| `GET /assistant/conversations/{id}` | owner | Conversation history for display |
| `GET /time/transitions?zone&from&to` | any | DST transitions, for the calendar and booking notes |
| `GET /api/health` | public | Liveness and database check |

### 6.7 Deployment

- `vercel.json` declares `services` (frontend, backend) with the rewrites `/api/(.*)` to the
  backend and `/(.*)` to the frontend.
- Neon: the pooled connection string goes in `DATABASE_URL`. In serverless, SQLAlchemy
  keeps no client-side pool and disables server-side prepared statements, as the pooler
  requires.
- Migrations run from a GitHub Actions workflow, never on cold start. The workflow runs
  `alembic upgrade head` against Neon on every push to the v2 branch. Seeding and demo
  reset are manually triggered workflows. The build session never needs direct access to
  Neon.
- Every branch push gets a preview deployment. Production (`master`) stays unchanged until
  the user switches it.
- Vercel usually password-protects preview links on new projects. `load_test.py` accepts an
  optional protection-bypass header, so the deployed load test works either way.
  Recruiters get the production link once the user switches it, not a preview.
- **User actions needed:**
  - Create a Neon database (or add Neon from Vercel's Storage tab). Set `DATABASE_URL` for
    Vercel's Preview environment, and as a GitHub Actions repository secret.
  - Change the Vercel project's root directory if it currently points at `slotzero-mvp/`.
  - Create a Claude API key with a monthly spend limit, and set it as `ANTHROPIC_API_KEY`
    in Vercel. Never commit it or paste it in chat.
  - For the deployed checks, either turn off preview protection or create a
    protection-bypass secret, and allow this session to reach the preview URL. Or check it
    yourself.

---

## 7. Testing and verification

| Layer | Tooling | Must cover |
|---|---|---|
| Domain unit | pytest + Hypothesis | Slot generation (split shifts, 15/30/60, fitting inside hours, blocks, past times); London and New York DST gaps and folds in both directions; overlap boundaries. Property test: random sequences of book, cancel and reschedule never produce overlapping confirmed appointments. |
| API integration | pytest + httpx against Postgres | Every brief rule; role checks; Asha cancelling Sam's booking returns 404 with no data; a missing or wrong CSRF token returns 403; invalid dates or times return 422 with a plain message; cutoffs; schedule and block conflicts; doctor cancel and reschedule; notification scope; `.ics` ownership |
| Concurrency | pytest, threads, separate connections | F4 |
| Frontend | Vitest + Testing Library | Time formatting in the three zones, including DST; hours-editor validation; slot-list states; next-appointment countdown |
| End-to-end | Playwright (Chromium, phone and desktop widths) | The brief's demo scenarios: Asha books Meera and both see correct local times; Asha books Alex; two browsers race for one slot; a cancellation under 2 hours is rejected; a failed reschedule keeps the original; a doctor changes hours and the slots change |
| Sandbox isolation | pytest | A sandbox A patient can't see or book a sandbox B doctor (404); expired sandboxes are deleted with everything in them; sandbox users can't sign in with a password |
| Assistant | pytest with a fake Anthropic client | The tool loop and its cap; every tool runs with the caller's permissions; proposals re-check availability; nothing is written until the person confirms; refusal and schema-failure handling; rate limits; disabled without a key |
| Protection | pytest | Each rate limit returns 429 at its threshold; security headers present |
| Accessibility | Playwright + axe-core | No serious or critical violations on the main pages |
| Performance | Lighthouse CLI, load script | The F26 targets |
| Parity | Checklist | Every scenario category in v1's 175 tests has a v2 equivalent before `slotzero-mvp/` is removed |

Coverage target: at least 85 % of backend lines, reported in CI. The builder may adjust
this for a module that genuinely can't be tested.

---

## 8. Delivery plan

These are vertical slices. Each one ends with tests passing, a commit and a Brain update.

0. **Preserve the submission.** Tag `hackathon-submission` at `39c555c` and push the tag.
1. **Foundation.** Backend skeleton with the controllable clock (F24), Postgres schema
   (including `sandbox_id`) and migrations, the domain engine ported with its tests, the
   auth API, rate-limit and security-header middleware (F22), Docker Compose, and CI with
   audits and Dependabot. A frontend shell with login and the demo banner. The first
   preview deploy, serving `/api/health`.
2. **Patient booking.** Doctor search, slots, booking (idempotency, the concurrency tests and
   the load script), my appointments, cancel, reschedule and history, with React pages and
   end-to-end tests.
3. **Doctor.** Settings editor, blocked periods, week calendar and day list, and doctor
   cancel and reschedule with a reason.
4. **Shared features.** Notification bell, next-appointment card, live polling, `.ics`
   download and clock-change days (F21).
5. **Demo experience.** Sandboxes with the "Try as" buttons (F27), and the race demo (F20).
6. **AI assistant (F17).**
7. **Parity and packaging.** Parity checklist, removal of `slotzero-mvp/`, v1 docs moved to
   `docs/v1/`, the README, decision records, case study and LICENSE (F25), the measured
   numbers (F26), the load test against the preview, and a Brain update.
8. **Production switch.** Only when the user says so: merge to `master`, set the production
   environment variables and verify.

---

## 9. Brief traceability (summary)

| Brief item | v2 coverage |
|---|---|
| Doctor hours with several ranges | F8 and domain validation |
| 15, 30 or 60 minutes; slot fits inside hours | Domain slot generation |
| Blocked time; bookings never silently disappear | Blocks API with the 409 conflict list (F9) |
| No overlap; adjacent allowed | Exclusion constraint and advisory lock (F1) |
| Cancel at least 2 h before; slot freed | Cancel policy; slots regenerated |
| Reschedule checked first; original intact | §6.3 |
| Duplicate submissions | Idempotency key with a unique constraint |
| History | `appointment_events` and the history UI |
| Three IANA zones, UTC storage, DST | Domain, `lib/time.ts` and tests |
| Login; roles enforced on the server | §6.4 |
| Browse, filter, book, view own | Patient slice |
| Doctor settings; own bookings only | Doctor slice |
| Slots generated, not hardcoded | Domain |
| Backend re-check; one winner in a race | §6.3 and F4 |
| Useful states and plain-language errors | §6.5 |
| Usable on a phone | §6.5 |

The full matrix in `13-REQUIREMENTS-TRACEABILITY.md` is updated as each slice lands.

---

## 10. Risks

| Risk | Mitigation |
|---|---|
| Vercel Services is in beta | Fall back to the classic `api/` function with rewrites (same domain) |
| Connection limits between serverless functions and Postgres | Neon's pooled endpoint; no client-side pool |
| The rewrite breaks a guarantee | Port the tests first in each slice; parity checklist; keep v1 until parity |
| Neon free-tier cold start (about 1 s after idle) | Acceptable; loading states cover it |
| Visitors clutter the demo database | Reset script; seeded data is editable, not hardcoded |
| Scope creep | §11; anything new goes through user approval |
| Assistant spend | Per-user and daily caps, the key's own spend limit, prompt caching, disabled without a key |
| Assistant misreads a date or zone | It only proposes; the server re-validates; the card shows both zones before the person confirms |
| Prompt injection through data the model reads | Tools return only data the caller may already see; nothing is written without a person's click |
| Abuse of the public demo | Rate limits on sandbox creation, the race demo and the assistant; sandboxes expire in 24 h |

---

## 11. Later (not in v2 unless the user asks)

- 6: Change-password page (login rate limiting moved into F22)
- 8: Request-ID logging and error tracking
- 10: Completed and no-show states, plus stats
- 11: Recurring breaks and multi-day leave
- 14: Holding a slot for 5 minutes during confirmation
- 15: Waitlist
- 18: Picking between the two occurrences of a time when clocks go back
- The assistant for doctors, and streaming assistant replies
- Email and SMS reminders
- Google Calendar sync

---

## 12. Left to the builder

- Exact library versions; uv or pip; SQLAlchemy ORM or Core, per query.
- Endpoint naming within §6.6's behaviour.
- Component breakdown and CSS organisation, keeping the v1 look.
- Polling intervals: 3–10 s for slots, 10–30 s for notifications.
