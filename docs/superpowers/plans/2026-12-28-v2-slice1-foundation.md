# SlotZero v2 — Slice 1: Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A tested FastAPI + PostgreSQL backend skeleton (domain engine, schema with the
exclusion constraint, auth API, rate limits, security headers) plus a React shell that can sign
in, wired into Docker Compose, CI and Vercel config.

**Architecture:** `backend/app` is layered: `core` (config, clock, errors, security), `domain`
(pure scheduling and time-zone logic), `db` (SQLAlchemy 2 models, engine, unit of work,
advisory lock), `services`, `api/v1`. `frontend/` is Vite + React + TypeScript, calling
`/api/v1` on the same origin (Vite proxy in dev, Vercel Services rewrites in prod).

**Tech Stack:** Python 3.12+, FastAPI 0.169, SQLAlchemy 2.1 (sync), psycopg 3, Alembic 1.20,
pytest + Hypothesis, ruff, mypy, uv. Node 22, React 19, Vite 8, TypeScript, React Router 7,
TanStack Query 5, Vitest, Playwright.

**Spec:** `docs/product/16-PRD-SLOTZERO-V2.md` (§5 F1–F3, F22, F23, F24; §6; §7; §8 step 1).
Brief rules: `docs/product/00-CHALLENGE-BRIEF.md`.

## Global Constraints

- Allowed zones exactly: `Asia/Kolkata`, `Europe/London`, `America/New_York` (IANA names; never fixed offsets).
- Appointment durations exactly 15, 30, 60 minutes.
- Patient cancel/reschedule cutoff: 2 hours before start.
- Instants stored as `timestamptz` UTC; API serializes instants as ISO 8601 with `Z`.
- Error body everywhere: `{"error": {"code": "<UPPER_SNAKE>", "message": "<plain language>"}}`.
- Session cookie `slotzero_session`: HttpOnly, SameSite=Lax, Secure unless `SLOTZERO_ENV=dev|test`; 7-day expiry.
- Every authenticated non-GET request must carry header `X-CSRF-Token` equal to the session's CSRF token.
- Backend reads time only through the `Clock` dependency.
- Postgres ≥ 16 with extension `btree_gist`.
- No real personal data; no secrets in the repo; new dependencies only those listed in this plan.
- Commit messages end with the session's attribution lines.

## Review Focus

1. Email with different case or surrounding spaces (`" Asha@SlotZero.demo "`) logs into the same account, and registering it again returns `409 EMAIL_TAKEN`. → Tasks 5–6.
2. A cookie for a logged-out or expired session returns `401 UNAUTHENTICATED`, never 500. → Task 6.
3. A malformed JSON body or missing or wrong-typed fields return `422 VALIDATION_ERROR` with a readable message. → Task 6.
4. A zone outside the three (`"UTC"`, `"Asia/Calcutta"`) is rejected with 422 at registration and `PATCH /me`. → Task 6.
5. Working hours that cross a DST gap or fold (London 2027-03-28 00:30–03:00, New York 2027-11-07 00:30–03:00) generate no slot inside the gap or fold, and don't crash. → Task 3.

---

### Task 1: Backend scaffold, config and clock

**Files:**
- Create: `backend/pyproject.toml`, `backend/app/__init__.py`, `backend/app/core/__init__.py`, `backend/app/core/config.py`, `backend/app/core/clock.py`, `backend/tests/__init__.py`, `backend/tests/unit/test_clock.py`, `backend/.gitignore`, `backend/.env.example`

**Interfaces:**
- Produces: `Settings` (frozen dataclass: `database_url: str`, `env: Literal["dev","test","prod"]`, `serverless: bool`, `cookie_secure: bool`, `anthropic_api_key: str | None`, `session_days: int = 7`); `get_settings() -> Settings` (reads `DATABASE_URL`, `SLOTZERO_ENV`, `VERCEL`, `ANTHROPIC_API_KEY`; `cookie_secure = env == "prod"`).
- Produces: `Clock` (Protocol, `now() -> datetime` aware UTC), `SystemClock`, `FixedClock(at: datetime)` with `.set(at)` and `.advance(delta)`.

- [ ] **Step 1:** `pyproject.toml` — runtime deps: `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2.1`, `psycopg[binary]>=3.3`, `alembic`, `tzdata`. Dev group: `pytest`, `pytest-cov`, `httpx`, `hypothesis`, `ruff`, `mypy`, `pip-audit`. ruff: line length 100, select E,F,I,B,UP,S (ignore S101 in tests). mypy: strict on `app`. pytest: `testpaths=["tests"]`.
- [ ] **Step 2:** Write failing tests `test_fixed_clock_returns_set_instant`, `test_fixed_clock_advance` (+30 min), `test_fixed_clock_rejects_naive_datetime` (`ValueError`), `test_system_clock_is_utc_aware` (`tzinfo == UTC`).
- [ ] **Step 3:** Run `cd backend && uv run pytest tests/unit/test_clock.py -q` → FAIL (import error).
- [ ] **Step 4:** Implement `core/clock.py` and `core/config.py`.
- [ ] **Step 5:** Run tests → PASS; `uv run ruff check . && uv run mypy app` → clean.
- [ ] **Step 6:** Commit `feat(backend): scaffold v2 backend with settings and injectable clock`.

### Task 2: Domain — time zones

**Files:**
- Create: `backend/app/domain/__init__.py`, `backend/app/domain/zones.py`, `backend/tests/unit/test_zones.py`

**Interfaces:**
- Produces: `ALLOWED_ZONES: tuple[str, ...]` (order: Asia/Kolkata, Europe/London, America/New_York); `is_allowed_zone(name: str) -> bool`; `class LocalTimeError(ValueError)` with attribute `kind: Literal["nonexistent", "ambiguous"]`; `local_to_utc(local: datetime, zone: str) -> datetime` (naive local in, aware UTC out; raises `LocalTimeError` for DST gaps and folds, `ValueError` for an aware input or a disallowed zone); `to_zone(instant: datetime, zone: str) -> datetime`.

- [ ] **Step 1:** Failing tests (port the intent of v1 `test_timezone_dst.py` and `test_core.py`):
  - `test_london_winter`: 2027-01-18 10:00 London → `2027-01-18T10:00Z`; same instant shows 15:30 in Kolkata and 05:00 in New York (the brief's cover example).
  - `test_london_summer`: 2027-07-01 10:00 London → 09:00Z.
  - `test_london_gap_rejected`: 2027-03-28 01:30 London → `LocalTimeError(kind="nonexistent")`.
  - `test_london_fold_rejected`: 2027-10-31 01:30 London → `kind="ambiguous"`.
  - `test_new_york_gap_rejected`: 2027-03-14 02:30 → nonexistent; `test_new_york_fold_rejected`: 2027-11-07 01:30 → ambiguous.
  - `test_kolkata_has_no_dst`: 2027-03-28 01:30 Kolkata converts fine (→ 2027-03-27T20:00Z).
  - `test_disallowed_zone`: `"UTC"` → ValueError; `test_aware_input_rejected`.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement with `zoneinfo`: try `fold=0` and `fold=1`, keep the candidates that round-trip to the same wall time (v1 `local_to_utc_strict` algorithm), zero candidates → nonexistent, two distinct → ambiguous.
- [ ] **Step 4:** Run → PASS. Commit `feat(domain): strict IANA local-time conversion`.

### Task 3: Domain — scheduling and policies

**Files:**
- Create: `backend/app/domain/scheduling.py`, `backend/app/domain/policies.py`, `backend/tests/unit/test_scheduling.py`, `backend/tests/unit/test_scheduling_properties.py`, `backend/tests/unit/test_policies.py`

**Interfaces:**
- Produces (`scheduling.py`): frozen dataclasses `TimeRange(start: time, end: time)`, `Interval(start: datetime, end: datetime)` (aware UTC; `start < end` enforced in `__post_init__`), `Slot(start: datetime, end: datetime)`; `WeeklyHours = dict[int, list[TimeRange]]` (0 = Monday); `DURATIONS = (15, 30, 60)`; `class ScheduleError(ValueError)`; `validate_weekly_hours(hours: WeeklyHours) -> WeeklyHours` (sorted copy; raises on weekday ∉ 0–6, `start >= end`, overlap within a day; touching ranges allowed); `overlaps(a: Interval, b: Interval) -> bool` (half-open); `generate_slots(*, local_day: date, zone: str, hours: WeeklyHours, duration_min: int, busy: Sequence[Interval], now: datetime) -> list[Slot]`; `hours_contain(*, zone: str, hours: WeeklyHours, interval: Interval) -> bool`.
- Produces (`policies.py`): `PATIENT_CHANGE_CUTOFF = timedelta(hours=2)`; `patient_can_change(start: datetime, now: datetime) -> bool` (`start - now >= cutoff`); `CANCEL_REASON_MIN, CANCEL_REASON_MAX = 3, 300`.

- [ ] **Step 1:** Failing tests in `test_scheduling.py`:
  - `test_split_shift_30min`: Mon 09:00–12:00 + 13:00–17:00 London, 30 min, empty busy, `now` the previous day → 14 slots, first `09:00Z` (winter), none starting 12:00–12:59.
  - `test_slot_must_fit`: 09:00–10:45 with 60 min → slots at 09:00 only... (09:00, and not 10:00).
  - `test_adjacent_busy_allowed`: busy 10:00–10:30 → 09:30 and 10:30 slots present, 10:00 absent.
  - `test_blocked_interval_removes_slots`: busy 13:00–15:00 → no slot starting 13:00–14:30.
  - `test_past_slots_hidden`: `now` = 10:10 local → first slot 10:30.
  - `test_day_off_returns_empty`; `test_duration_must_be_allowed` (45 → ScheduleError).
  - `test_london_gap_day_skips_missing_hour` (Review Focus 5): Sun 2027-03-28, hours 00:30–03:00, 30 min → local starts 00:30, 02:00, 02:30 only (01:00–01:59 doesn't exist; the 00:30 slot ends 01:00, which is nonexistent → skipped, so expect `[02:00, 02:30]`; assert no slot's UTC span ≠ 30 min).
  - `test_new_york_fold_day_skips_ambiguous_hour`: Sun 2027-11-07 00:30–03:00 → no slot whose start or end falls in 01:00–01:59 local.
  - `test_validate_overlap_rejected`, `test_validate_touching_ok`, `test_validate_start_after_end_rejected`.
  - `test_hours_contain_true_and_false` (inside, partly outside, crossing midnight → False).
- [ ] **Step 2:** `test_scheduling_properties.py` (Hypothesis, 200 examples): for random valid weekly hours on a random weekday, a random duration from DURATIONS, and random busy intervals, every generated slot (a) has length = duration, (b) is inside the hours (`hours_contain`), (c) overlaps no busy interval, (d) starts after `now`, and (e) slots don't overlap each other.
- [ ] **Step 3:** `test_policies.py`: exactly 2 h before → allowed; 1 h 59 m → not; past → not.
- [ ] **Step 4:** Run → FAIL. Implement (walk each range from its start in `duration` steps on naive local wall time, convert start and end with `local_to_utc`, skip on `LocalTimeError` or when the UTC span ≠ duration, filter by `now` and `busy`). Run → PASS.
- [ ] **Step 5:** Commit `feat(domain): slot generation, hours validation and change policy`.

### Task 4: Database schema, migration and constraint tests

**Files:**
- Create: `backend/app/db/__init__.py`, `backend/app/db/models.py`, `backend/app/db/engine.py`, `backend/alembic.ini`, `backend/migrations/env.py`, `backend/migrations/script.py.mako`, `backend/migrations/versions/0001_initial.py`, `backend/tests/conftest.py`, `backend/tests/factories.py`, `backend/tests/integration/test_schema_constraints.py`, `backend/scripts/local_pg.sh`

**Interfaces:**
- Produces (`models.py`, SQLAlchemy 2 declarative, table names per PRD §6.2): `Sandbox`, `User`, `Doctor`, `WeeklyHour`, `BlockedPeriod`, `Appointment`, `AppointmentEvent`, `SessionRecord` (table `sessions`), `RateLimit` (table `rate_limits`). Text columns with CHECK constraints instead of PG enums: `users.role IN ('doctor','patient')`, `users.timezone IN (<3 zones>)`, `doctors.consultation_minutes IN (15,30,60)`, `appointments.status IN ('confirmed','cancelled')`, `appointment_events.action IN ('booked','cancelled','rescheduled')`. Unique index on `lower(email)`. `UNIQUE(patient_id, idempotency_key)`. Exclusion constraint `appointments_no_overlap` exactly as in PRD F1. All FKs from `users` → `ON DELETE CASCADE`.
- Produces (`engine.py`): `make_engine(settings: Settings) -> Engine` (`NullPool` and `connect_args={"prepare_threshold": None}` when `settings.serverless`); `make_sessionmaker(engine) -> sessionmaker[Session]`; `unit_of_work(factory) -> ContextManager[Session]` (commit on success, rollback on error); `lock_doctor(session: Session, doctor_id: int) -> None` (`SELECT pg_advisory_xact_lock(:id)`).
- Produces (tests): fixtures `engine` (session scope: drop/recreate schema `public`, `alembic upgrade head`), `db` (function scope: Session; `TRUNCATE ... RESTART IDENTITY CASCADE` on every table after each test), `clock` (`FixedClock(2027-01-11T08:00Z)`, a Monday). Factories: `make_patient(db, *, email="asha@test.dev", zone="Asia/Kolkata", password="password-123") -> User`, `make_doctor(db, *, email, zone="Europe/London", minutes=30, hours: WeeklyHours | None = Mon–Fri 09–12,13–17) -> User`.

- [ ] **Step 1:** `scripts/local_pg.sh start|stop`: `initdb` into `${PGDATA:-/tmp/slotzero-pg}`, start on port 54329, create DB `slotzero_test`; prints the `TEST_DATABASE_URL` (`postgresql+psycopg://postgres@localhost:54329/slotzero_test`). Verify: `psql ... -c "CREATE EXTENSION btree_gist"` succeeds.
- [ ] **Step 2:** Failing tests in `test_schema_constraints.py`:
  - `test_migration_creates_all_tables` (inspector lists the nine tables).
  - `test_overlapping_confirmed_rejected_by_database`: insert 10:00–10:30 and 10:15–10:45 directly for the same doctor → `IntegrityError` with `pgcode == "23P01"`.
  - `test_adjacent_confirmed_allowed` (10:00–10:30 + 10:30–11:00).
  - `test_cancelled_does_not_block`: cancelled 10:00–10:30 + confirmed 10:00–10:30 → OK.
  - `test_other_doctor_same_time_allowed`.
  - `test_idempotency_key_unique_per_patient` (23505).
  - `test_email_unique_case_insensitive` (`A@x.dev` then `a@x.dev` → 23505).
  - `test_timezone_check_rejects_utc`.
  - `test_delete_sandbox_cascades` (sandbox → users → appointments all gone).
- [ ] **Step 3:** Run with `TEST_DATABASE_URL=... uv run pytest tests/integration/test_schema_constraints.py -q` → FAIL. Implement models + migration (`CREATE EXTENSION IF NOT EXISTS btree_gist`). Run → PASS.
- [ ] **Step 4:** Commit `feat(db): postgres schema with exclusion constraint and alembic migration`.

### Task 5: Security, auth service and rate limits

**Files:**
- Create: `backend/app/core/security.py`, `backend/app/core/errors.py`, `backend/app/services/__init__.py`, `backend/app/services/auth.py`, `backend/app/services/rate_limit.py`, `backend/tests/unit/test_security.py`, `backend/tests/integration/test_auth_service.py`, `backend/tests/integration/test_rate_limit.py`

**Interfaces:**
- Produces (`security.py`): `hash_password(pw: str) -> str` (scrypt, v1 format `scrypt$salt$digest`); `verify_password(pw: str, stored: str) -> bool` (False for `UNUSABLE_PASSWORD = "!"`); `new_token() -> str`; `hash_token(token: str) -> str` (sha256 hex).
- Produces (`errors.py`): `AppError(status: int, code: str, message: str)`.
- Produces (`services/auth.py`): `normalize_email(raw: str) -> str` (strip + lower); `register_patient(db, *, full_name: str, email: str, password: str, timezone: str, now: datetime) -> User` (AppError 409 `EMAIL_TAKEN`); `authenticate(db, *, email: str, password: str) -> User | None`; `create_session(db, *, user_id: int, now: datetime, days: int) -> tuple[str, str]` (raw token, csrf); `user_for_token(db, *, token: str, now: datetime) -> AuthUser | None` (None if missing or expired); `delete_session(db, *, token: str) -> None`; `set_timezone(db, *, user_id: int, zone: str) -> None`. `AuthUser` = frozen dataclass `id, full_name, email, role, timezone, sandbox_id: UUID | None, csrf_token`.
- Produces (`services/rate_limit.py`): `hit(db, *, key: str, limit: int, window: timedelta, now: datetime) -> None` (atomic `INSERT ... ON CONFLICT (key, window_start) DO UPDATE SET count = rate_limits.count + 1 RETURNING count`, where `window_start` = `now` floored to the window; raises `AppError(429, "RATE_LIMITED", "Too many attempts. Try again in a few minutes.")` when count > limit).

- [ ] **Step 1:** Failing tests: hash/verify round trip, wrong password False, unusable marker False; `test_register_normalizes_email` (Review Focus 1), `test_register_duplicate_email_any_case_409`, `test_authenticate_with_spaces_and_case`, `test_session_expires_by_clock` (clock + 7 days + 1 s → None), `test_deleted_session_is_none`; rate limit: 10 hits OK, 11th → 429; new window resets.
- [ ] **Step 2:** Run → FAIL. Implement. Run → PASS. Commit `feat(auth): password hashing, sessions and postgres rate limiter`.

### Task 6: API app, auth routes, headers, errors, health

**Files:**
- Create: `backend/app/main.py`, `backend/app/api/__init__.py`, `backend/app/api/deps.py`, `backend/app/api/middleware.py`, `backend/app/api/v1/__init__.py`, `backend/app/api/v1/auth.py`, `backend/app/schemas/__init__.py`, `backend/app/schemas/auth.py`, `backend/app/export_openapi.py`, `backend/tests/integration/test_auth_api.py`, `backend/tests/integration/test_app_basics.py`

**Interfaces:**
- Consumes: Tasks 1, 4, 5.
- Produces: `create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI` (docs at `/api/docs`, schema at `/api/openapi.json`; `app = create_app()` at module level, built lazily so imports in tests don't need env); deps `get_db`, `get_clock`, `current_user -> AuthUser` (401 `UNAUTHENTICATED`), `require_role(role) -> Depends`, `require_csrf` (403 `CSRF_INVALID`), `client_ip(request) -> str` (first `x-forwarded-for` entry, else `request.client.host`).
- Routes (all under `/api/v1`):
  - `POST /auth/register` `{full_name, email, password, timezone}` → 201 `MeResponse`, sets the cookie (auto sign-in). Name 2–80 chars, password ≥ 10 chars, zone ∈ ALLOWED_ZONES. Rate limit `register:{ip}` 5/hour.
  - `POST /auth/login` `{email, password}` → 200 `MeResponse` + cookie; 401 `INVALID_CREDENTIALS` ("Email or password is incorrect."). Rate limits `login:{ip}:{email}` 10/15 min and `login:{ip}` 30/15 min.
  - `POST /auth/logout` (CSRF) → 204, clears the cookie.
  - `GET /auth/me` → 200 `MeResponse` or 401.
  - `PATCH /me` `{timezone}` (CSRF) → 200 `MeResponse`.
  - `GET /api/health` → `{"status":"ok","database":"ok"}` (503 with `"database":"error"` when `SELECT 1` fails).
- `MeResponse = {"user": {id, full_name, email, role, timezone, is_demo: bool}, "csrf_token": str}`.
- Middleware: security headers on every response (`Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; base-uri 'self'` for JSON; `/api/docs` exempt from CSP), `Strict-Transport-Security: max-age=63072000` (prod only), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`; `Cache-Control: no-store` on `/api/v1/*`.
- Error handlers: `AppError` → its status/body; `RequestValidationError` → 422 `VALIDATION_ERROR` with message `"<field>: <reason>"` for the first error; unhandled → 500 `INTERNAL_ERROR` "Something went wrong. Please try again." (no stack trace).

- [ ] **Step 1:** Failing tests `test_auth_api.py`: register → 201 + cookie + role patient (body `role` is ignored if sent); register disallowed zone → 422 (Review Focus 4); login wrong password → 401 code; login email `" ASHA@test.dev "` works; me without cookie → 401; me after logout → 401 (Review Focus 2); patch me without CSRF → 403; with CSRF → zone changed; patch me `"Asia/Calcutta"` → 422; 11th login attempt → 429; expired session (advance clock 8 days) → 401.
- [ ] **Step 2:** Failing tests `test_app_basics.py`: health 200; security headers present on `/api/v1/auth/me`; malformed JSON → 422 `VALIDATION_ERROR` (Review Focus 3); missing field → 422 with field name in message; unknown route → 404 JSON error shape.
- [ ] **Step 3:** Run → FAIL. Implement. Run → PASS. `uv run ruff check . && uv run mypy app`.
- [ ] **Step 4:** `uv run python -m app.export_openapi > ../frontend/openapi.json` works (used in Task 8).
- [ ] **Step 5:** Commit `feat(api): auth endpoints, error contract, security headers, health`.

### Task 7: Seed data and operator scripts

**Files:**
- Create: `backend/app/demo/__init__.py`, `backend/app/demo/personas.py`, `backend/scripts/seed.py`, `backend/scripts/create_doctor.py`, `backend/tests/integration/test_seed.py`

**Interfaces:**
- Produces: `PERSONAS: tuple[PersonaSpec, ...]` (`key, full_name, email_local, role, timezone, specialization | None, bio, minutes, hours: WeeklyHours | None`) — keys `meera` (Dr. Meera Sharma, General Practitioner, Europe/London, 30), `alex` (Dr. Alex Morgan, Family Medicine, America/New_York, 30), `asha` (Asha Verma, patient, Asia/Kolkata), `sam` (Sam Taylor, patient, America/New_York), plus doctors `priya` (Dr. Priya Nair, Dermatology, Asia/Kolkata, 15), `oliver` (Dr. Oliver Bennett, Cardiology, Europe/London, 60), `maria` (Dr. Maria Santos, Pediatrics, America/New_York, 30), `arjun` (Dr. Arjun Mehta, Psychiatry, Asia/Kolkata, 60). Default hours Mon–Fri 09:00–12:00 and 13:00–17:00. All names fictional.
- Produces: `seed_global(db, *, password: str, now: datetime) -> int` (creates the personas with emails `<key>@slotzero.demo` if none exist; returns the number created; idempotent). Script: `uv run python -m scripts.seed` reads `SLOTZERO_SEED_PASSWORD` or generates and prints one. `create_doctor.py` ported from v1 (argparse; password via `getpass`).

- [ ] **Step 1:** Failing tests: seed creates 8 users with 6 doctors, each doctor's hours pass `validate_weekly_hours`; second run creates 0; doctor emails lowercase.
- [ ] **Step 2:** Implement → PASS. Commit `feat(seed): fictional demo personas and operator scripts`.

### Task 8: Frontend shell

**Files:**
- Create: `frontend/` via `npm create vite@latest frontend -- --template react-ts`, then: `frontend/vite.config.ts` (proxy `/api` → `http://localhost:8000`; Vitest `environment: "jsdom"`), `frontend/src/main.tsx`, `src/app/App.tsx`, `src/app/routes.tsx`, `src/app/AuthProvider.tsx`, `src/app/RequireRole.tsx`, `src/app/Layout.tsx`, `src/components/DemoBanner.tsx`, `src/components/Toast.tsx`, `src/api/client.ts`, `src/api/schema.d.ts` (generated), `src/features/auth/LoginPage.tsx`, `src/features/auth/RegisterPage.tsx`, `src/features/patient/PatientHome.tsx` (placeholder), `src/features/doctor/DoctorHome.tsx` (placeholder), `src/styles/tokens.css`, `src/styles/app.css`, tests `src/api/client.test.ts`, `src/features/auth/LoginPage.test.tsx`
- Deps: `react-router`, `@tanstack/react-query`, `@fontsource/dm-sans`, `@fontsource/manrope`. Dev: `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, `openapi-typescript`, `@playwright/test` (version = the preinstalled Playwright).

**Interfaces:**
- Produces: `apiFetch<T>(path: string, init?: { method?: string; body?: unknown }) : Promise<T>` (prefixes `/api/v1`, `credentials: "same-origin"`, JSON body, adds `X-CSRF-Token` from `setCsrfToken(token: string | null)` on non-GET, returns `undefined` for 204, throws `ApiError { status: number; code: string; message: string }` built from the error body, or code `NETWORK_ERROR` with message "Can't reach SlotZero. Check your connection and try again."); `useAuth(): { me: Me | null; loading: boolean; login(email, password); register(input); logout(); setTimezone(zone) }`; npm scripts `dev`, `build`, `test`, `lint`, `typecheck`, `gen:api` (`openapi-typescript openapi.json -o src/api/schema.d.ts`), `e2e`.
- Styles: port v1 tokens (`--navy:#101b2d`, `--mint:#ddf5eb`, `--green:#16865e`, …) and the sidebar, card, button and notice styles from `slotzero-mvp/static/styles.css`; fonts DM Sans (body) and Manrope (headings), self-hosted via @fontsource.

- [ ] **Step 1:** Failing tests: `client.test.ts` — POST sends `X-CSRF-Token` after `setCsrfToken("t")`; GET doesn't; a 409 body becomes `ApiError` with code and message; a fetch rejection becomes `NETWORK_ERROR`. `LoginPage.test.tsx` — the demo banner text "Demo: fictional data only" is present; a 401 shows "Email or password is incorrect."; success navigates to `/patient` for a patient and `/doctor` for a doctor.
- [ ] **Step 2:** Run `npm test` → FAIL. Implement. Run `npm test && npm run lint && npm run typecheck && npm run build` → all pass.
- [ ] **Step 3:** Commit `feat(frontend): React shell with auth, API client and v1 visual tokens`.

### Task 9: Dev stack, CI, deployment config, e2e smoke, Brain

**Files:**
- Create: `docker-compose.yml`, `vercel.json`, `.github/workflows/ci.yml`, `.github/workflows/db.yml`, `.github/dependabot.yml`, `frontend/playwright.config.ts`, `frontend/e2e/smoke.spec.ts`, `backend/README.md`
- Modify: `.gitignore`, `docs/INDEX.md`, `docs/product/13-REQUIREMENTS-TRACEABILITY.md` (add a "v2 status" column, filled in for slice 1), `docs/operations/09-SETUP-AND-DEPLOYMENT.md` (v2 local run section)

**Interfaces:**
- `docker-compose.yml`: `db` (postgres:16, healthcheck), `backend` (runs `alembic upgrade head`, the seed, then `uvicorn app.main:app --reload --port 8000`), `frontend` (`npm run dev -- --host`).
- `vercel.json`: services `frontend` (root `frontend/`) and `backend` (root `backend/`, entrypoint `app.main:app`); rewrites `/api/(.*)` → backend, `/(.*)` → frontend; response headers for frontend HTML (CSP `default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'`).
- `ci.yml` jobs: `backend` (Python 3.12, `postgres:16` service, `uv sync`, ruff check + format check, mypy, pytest with coverage summary, `pip-audit`); `frontend` (Node 22, `npm ci`, lint, typecheck, test, build, `npm audit --audit-level=high`); `e2e` (needs both; postgres service; migrate + seed; Playwright Chromium against uvicorn + `vite preview`).
- `db.yml`: on push to `claude/bold-dijkstra-gowr0u` and `workflow_dispatch` (input `seed: boolean`) → `alembic upgrade head` (and the seed) against `secrets.DATABASE_URL`; the job is skipped when the secret is empty.
- `dependabot.yml`: pip (`/backend`), npm (`/frontend`), github-actions; weekly.

- [ ] **Step 1:** Write `frontend/e2e/smoke.spec.ts`: seeded `asha@slotzero.demo` signs in → URL `/patient`, heading contains "Asha", demo banner visible; signing out returns to `/login`.
- [ ] **Step 2:** Run locally: backend on local Postgres (seeded with `SLOTZERO_SEED_PASSWORD`), `npm run e2e` → PASS.
- [ ] **Step 3:** Validate the YAML files parse (`python -c "import yaml,sys; [yaml.safe_load(open(f)) for f in sys.argv[1:]]" ...`) and `vercel.json` is valid JSON.
- [ ] **Step 4:** Update the Brain docs listed above (mark items *Implemented (v2)* only where tests passed).
- [ ] **Step 5:** Full verification: backend `pytest -q` (all), ruff, mypy; frontend test, lint, typecheck, build, e2e. Commit `chore: docker compose, CI, Vercel services config and e2e smoke`. Push (retry if access is restored).

---

## Later slices (a plan is written at the start of each)

| Slice | Plan file | Builds on |
|---|---|---|
| 2 Patient booking | `2026-12-xx-v2-slice2-patient-booking.md` | `generate_slots`, `lock_doctor`, `unit_of_work`, `AuthUser`, `apiFetch` |
| 3 Doctor | `…-slice3-doctor.md` | Slice 2 booking service (reschedule/cancel internals) |
| 4 Shared features | `…-slice4-shared.md` | events table; adds the `notifications` migration |
| 5 Demo experience | `…-slice5-demo.md` | `PERSONAS`, `users.sandbox_id`, booking service |
| 6 AI assistant | `…-slice6-assistant.md` | read services and proposal validation; adds assistant tables |
| 7 Parity and packaging | `…-slice7-packaging.md` | everything |
| 8 Production switch | user decision only | — |
