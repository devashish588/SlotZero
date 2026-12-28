# SlotZero v2 — Slice 2: Patient Booking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Patients can find doctors, see generated open slots in their own zone, book (idempotent,
race-safe), view, cancel and reschedule their appointments, and doctors see the bookings made with
them, with the concurrency guarantee proven by tests and a load script.

**Architecture:** New backend services `availability` (busy intervals + slots across doctor/patient
zones), `doctors` (search, sandbox-scoped), `booking` (book / cancel / reschedule per PRD §6.3)
and `appointments` (read models + history), exposed under `/api/v1`. Frontend adds patient pages
(find doctors, book, my appointments, appointment detail, reschedule), a minimal doctor bookings
list, and `lib/time.ts` for zone-correct display.

**Tech Stack:** as slice 1 (FastAPI, SQLAlchemy 2, Postgres, pytest/Hypothesis; React, TanStack
Query, Vitest, Playwright). New dev dependency: none. `httpx2` (already present) for the load script.

**Spec:** `docs/product/16-PRD-SLOTZERO-V2.md` (§4.3, §5 F1 F4 F13 + carried-over rules, §6.3,
§6.5, §6.6, §7). Brief: `docs/product/00-CHALLENGE-BRIEF.md` (02, 03, 04.2, 04.4–04.8, 05).
Slice 1 interfaces: `app/domain/scheduling.py`, `app/domain/zones.py`, `app/domain/policies.py`,
`app/db/engine.py` (`unit_of_work`, `lock_doctor`), `app/db/queries.py`, `app/api/deps.py`.

## Global Constraints

- Everything in slice 1's Global Constraints still binds.
- Conflict codes: `SLOT_TAKEN` = a confirmed appointment holds some of the requested time (found
  by the re-check or by `23P01`); `SLOT_UNAVAILABLE` = the time was never offered (outside hours,
  blocked, past, off-grid, beyond the horizon).
- Every patient-facing date (`date`, `available_on`) is a calendar date **in the patient's zone**.
- A patient can see and book only doctors with the same `sandbox_id` as theirs (NULL = global).
- A non-owned appointment is `404 NOT_FOUND` ("Appointment not found."), never 403.
- Booking horizon: 90 days ahead of today in the patient's zone (`MAX_DAYS_AHEAD = 90`).
- Instants in JSON are ISO 8601 UTC with `Z`; the frontend formats them in the **profile** zone.
- Booking transactions take `lock_doctor(doctor_id)` before any read used for the decision.

## Review Focus

1. A `start_at` that is off the slot grid (10:05), in the past, or beyond 90 days → `409 SLOT_UNAVAILABLE` with a plain message, never a 500. → Task 3.
2. Asha (Kolkata) browsing Dr. Alex (New York) on one Kolkata date sees every slot that falls in that date (spanning two New York dates), none duplicated or lost. → Task 2.
3. A double-clicked or retried booking with the same idempotency key yields exactly one appointment, and the UI shows one success. → Tasks 3, 6.
4. A patient asking for a doctor or slot in another sandbox gets 404, and search never lists it. → Task 2.
5. Rescheduling to a slot that was taken a moment ago, or to the same time, leaves the original untouched with a clear message. → Tasks 3, 7.

---

### Task 1: Availability service

**Files:** Create `backend/app/services/availability.py`, `backend/tests/integration/test_availability.py`. Modify `backend/app/domain/policies.py` (add `MAX_DAYS_AHEAD = 90`).

**Interfaces:**
- Produces: `doctor_hours(db, doctor_id: int) -> WeeklyHours`; `busy_intervals(db, *, doctor_id: int, start: datetime, end: datetime, exclude_appointment_id: int | None = None) -> list[Interval]` (confirmed appointments + blocked periods overlapping `[start, end)`); `slots_for_doctor_day(db, *, doctor: DoctorRow, local_day: date, now: datetime, exclude_appointment_id: int | None = None) -> list[Slot]`; `slots_for_patient_day(db, *, doctor: DoctorRow, patient_zone: str, patient_day: date, now: datetime, exclude_appointment_id: int | None = None) -> list[Slot]` (computes the patient day's UTC bounds, generates the 1–2 overlapping doctor-local days, keeps slots whose start is inside the patient day, sorted, de-duplicated); `DoctorRow` = frozen dataclass `id, full_name, specialization, bio, timezone, consultation_minutes, sandbox_id`; `load_doctor(db, doctor_id: int) -> DoctorRow | None`.

- [ ] **Step 1:** Failing tests: `test_busy_includes_confirmed_and_blocks_not_cancelled`; `test_exclude_appointment_frees_its_time`; `test_slots_for_doctor_day_skip_booked` (Meera Mon 2027-01-11, book 10:00 → 10:00 missing, 09:30/10:30 present); `test_kolkata_patient_day_spans_two_new_york_days` (Review Focus 2: Alex Mon–Fri 09–12/13–17 NY; Asha's 2027-01-12 IST covers NY Mon 13:30→ Tue 13:30; expect slots from NY Mon 13:30–17:00 and Tue 09:00–12:00 + 13:00–13:30, all starts inside the IST day, strictly increasing, no duplicates); `test_patient_day_in_past_returns_empty`.
- [ ] **Step 2:** Run `uv run pytest tests/integration/test_availability.py -q` → FAIL (import). Implement. → PASS. Commit `feat(booking): availability across doctor and patient zones`.

### Task 2: Doctor search and detail API

**Files:** Create `backend/app/services/doctors.py`, `backend/app/schemas/doctors.py`, `backend/app/api/v1/doctors.py`, `backend/tests/integration/test_doctors_api.py`. Modify `backend/app/api/v1/__init__.py`.

**Interfaces:**
- Produces: `search(db, *, viewer: AuthUser, name: str, specialization: str, available_on: date | None, now: datetime) -> list[DoctorSummary]` (case-insensitive `ILIKE` on name/specialization; same-sandbox only; if `available_on` given, only doctors with ≥ 1 slot that patient-day; `next_available` = first slot within 14 patient-days from today; ordered by name); `visible_doctor(db, *, viewer: AuthUser, doctor_id: int) -> DoctorRow` (raises `AppError(404, "NOT_FOUND", "Doctor not found.")`).
- Schemas: `DoctorSummary {id, full_name, specialization, bio, timezone, consultation_minutes, next_available: datetime | None, available_count: int | None}`; `SlotOut {start_at, end_at}`; `SlotsResponse {date: date, doctor_timezone: str, slots: list[SlotOut]}`.
- Routes (patient only): `GET /api/v1/doctors?name=&specialization=&available_on=YYYY-MM-DD`; `GET /api/v1/doctors/{id}`; `GET /api/v1/doctors/{id}/slots?date=YYYY-MM-DD&exclude_appointment_id=` (exclude only honoured for the caller's own confirmed appointment with that doctor, else ignored); invalid date → 422; date beyond the horizon → 422 "You can book up to 90 days ahead."; past date → 200 with `slots: []`.

- [ ] **Step 1:** Failing tests: search lists seeded doctors sorted; name and specialization filters (case-insensitive); `available_on` drops a doctor with no hours that day; `next_available` present; doctor role → 403; sandbox isolation (Review Focus 4: doctor with another `sandbox_id` absent from search, 404 on detail and slots); slots for a weekend date empty; bad date `2027-02-30` → 422; 91 days ahead → 422; exclude of someone else's appointment ignored.
- [ ] **Step 2:** FAIL → implement → PASS. Commit `feat(api): doctor search, profile and open slots`.

### Task 3: Booking service (book, cancel, reschedule)

**Files:** Create `backend/app/services/booking.py`, `backend/tests/integration/test_booking_service.py`.

**Interfaces:**
- Produces: `BookingResult` frozen dataclass `(appointment: Appointment, created: bool)`; `book(db, *, patient: AuthUser, doctor_id: int, start_at: datetime, idempotency_key: str, now: datetime) -> BookingResult` (PRD §6.3; the insert runs inside `db.begin_nested()` so `IntegrityError` can be mapped: `23P01` → `AppError(409, "SLOT_TAKEN", "Someone just booked that time. Please choose another slot.")`, idempotency `23505` → re-read and return `created=False`); `cancel_by_patient(db, *, patient: AuthUser, appointment_id: int, now: datetime) -> Appointment` (`409 ALREADY_CANCELLED`; `409 CANCEL_WINDOW_CLOSED` "Appointments can be cancelled up to 2 hours before they start."); `reschedule_by_patient(db, *, patient: AuthUser, appointment_id: int, new_start_at: datetime, now: datetime) -> Appointment` (`409 CHANGE_WINDOW_CLOSED` "Appointments can be rescheduled up to 2 hours before they start."; same time → `409 SAME_TIME` "Your appointment is already at that time."; otherwise the book checks with the appointment excluded; updates in place). Each writes one `AppointmentEvent` (`booked` / `cancelled` / `rescheduled` with old/new starts). `SLOT_UNAVAILABLE` message: "That time isn't available. Please choose another slot." (past: "That time has already passed.").

- [ ] **Step 1:** Failing tests: book creates appointment + `booked` event; same key + same slot → `created=False`, one row; same key + other slot → `409 IDEMPOTENCY_KEY_REUSED`; off-grid 10:05 → SLOT_UNAVAILABLE; past → SLOT_UNAVAILABLE "already passed"; > 90 days → SLOT_UNAVAILABLE; blocked time → SLOT_UNAVAILABLE; taken slot → SLOT_TAKEN; other sandbox doctor → 404; adjacent booking allowed; cancel frees the slot (slot reappears in `slots_for_doctor_day`); cancel at exactly 2 h allowed, 1 h 59 m → `CANCEL_WINDOW_CLOSED`; cancel someone else's → 404; cancel twice → `ALREADY_CANCELLED`; reschedule moves start/end + event with old/new; reschedule onto a taken slot → `SLOT_TAKEN` and original unchanged (Review Focus 5); reschedule to same time → `SAME_TIME`; reschedule inside 2 h → `CHANGE_WINDOW_CLOSED`.
- [ ] **Step 2:** FAIL → implement → PASS. Commit `feat(booking): race-safe book, cancel and reschedule`.

### Task 4: Concurrency proof and load script

**Files:** Create `backend/tests/concurrency/__init__.py`, `backend/tests/concurrency/test_races.py`, `backend/scripts/load_test.py`, `backend/tests/integration/test_load_script.py`.

**Interfaces:**
- Produces: `scripts/load_test.py` with subcommands `prepare --doctor-email E --count N --out FILE` (creates N fictional `loadtest-<i>@slotzero.test` patients and a session for each directly in the DB, writes `[{token, csrf}]` JSON), `run --base-url URL --sessions FILE --doctor-id ID --start-at ISO [--bypass-token T]` (fires N concurrent `POST /api/v1/appointments` with httpx2 async, prints a summary table: counts by status/code, p50/p95 ms, exit code 0 only if exactly one 201), `cleanup` (deletes `loadtest-*` users; cascades).
- Test helpers: `run_parallel(n: int, fn: Callable[[int], T]) -> list[T | Exception]` (threads + a `Barrier` so all start together).

- [ ] **Step 1:** Failing tests in `test_races.py`: `test_fifty_patients_one_slot_full_path` (50 patients, 50 threads, each `unit_of_work` + `book` → exactly 1 success, 49 `AppError` code `SLOT_TAKEN`, 1 confirmed row); `test_database_alone_rejects_overlaps` (50 threads raw `INSERT` of overlapping confirmed rows, no lock/check → 1 row, 49 `23P01`); `test_same_idempotency_key_ten_times` (10 threads → 1 row, every result has the same appointment id).
- [ ] **Step 2:** `test_load_script.py`: `prepare` writes N sessions that authenticate (`user_for_token`), `cleanup` removes them. (The `run` subcommand is exercised manually against a live server; record the output in `docs/verification/V2-LOAD-TEST.md`.)
- [ ] **Step 3:** FAIL → implement → PASS. Run `run` locally against uvicorn with 50 sessions; save the output to `docs/verification/V2-LOAD-TEST.md`. Commit `test(booking): 50-way race and load-test script`.

### Task 5: Appointments API

**Files:** Create `backend/app/services/appointments.py`, `backend/app/schemas/appointments.py`, `backend/app/api/v1/appointments.py`, `backend/tests/integration/test_appointments_api.py`. Modify `backend/app/api/v1/__init__.py`; regenerate `frontend/openapi.json` and `frontend/src/api/schema.d.ts`.

**Interfaces:**
- Schemas: `PersonOut {id, full_name, timezone}`; `DoctorBrief {id, full_name, specialization, timezone}`; `AppointmentOut {id, doctor: DoctorBrief, patient: PersonOut, start_at, end_at, status, cancel_reason: str | None, created_at, can_change: bool}` (`can_change` = confirmed and `patient_can_change`); `EventOut {action, actor_name, actor_role, created_at, old_start_at, new_start_at, reason}`; `BookRequest {doctor_id: int, start_at: datetime, idempotency_key: str (1–100)}`; `RescheduleRequest {start_at: datetime}`.
- Routes: `POST /api/v1/appointments` (patient, CSRF) → 201 when created, 200 when idempotent replay; `GET /api/v1/appointments?when=upcoming|past` (patient: own; doctor: theirs; upcoming = confirmed with `end_at > now` ascending; past = everything else, descending, limit 50); `GET /api/v1/appointments/{id}`; `GET /api/v1/appointments/{id}/history` (oldest first); `POST /api/v1/appointments/{id}/cancel` (patient, CSRF); `POST /api/v1/appointments/{id}/reschedule` (patient, CSRF). Rate limit booking writes `book:{user_id}` 30/hour.

- [ ] **Step 1:** Failing tests (the brief's scenarios): Asha books Meera 2027-01-18 10:00Z → 201; replay → 200 same id; Meera's `GET /appointments` lists it with patient Asha (zone Asia/Kolkata), and Asha's lists doctor Meera (zone Europe/London) — same instant; Sam can't GET/cancel/reschedule Asha's (404, body has no Asha data) (brief 05); doctor can't POST /appointments (403); missing CSRF → 403; `start_at` without zone (`"2027-01-18T10:00:00"`) → 422; cancel/reschedule codes surface as 409 with messages; `history` shows booked → rescheduled → cancelled with actor names.
- [ ] **Step 2:** FAIL → implement → PASS. Regenerate the OpenAPI types (`npm run gen:api`). Commit `feat(api): appointments — book, list, detail, history, cancel, reschedule`.

### Task 6: Frontend — time helpers, find doctors, booking page

**Files:** Create `frontend/src/lib/time.ts`, `frontend/src/lib/time.test.ts`, `frontend/src/features/patient/FindDoctorsPage.tsx`, `frontend/src/features/patient/DoctorBookingPage.tsx`, `frontend/src/features/patient/SlotPicker.tsx`, `frontend/src/features/patient/DoctorBookingPage.test.tsx`, `frontend/src/api/hooks.ts`. Modify `frontend/src/app/routes.tsx`, `frontend/src/app/Layout.tsx` (nav), `frontend/src/styles/app.css`.

**Interfaces:**
- `lib/time.ts`: `formatInZone(iso: string, zone: string, style: 'datetime' | 'date' | 'time' | 'day'): string` (`en-GB`, `Intl.DateTimeFormat` with `timeZone`; e.g. `datetime` → "Mon 18 Jan, 15:30"); `zoneCity(zone: string): string` ("Kolkata", "London", "New York"); `todayIn(zone: string, now?: Date): string` (`YYYY-MM-DD`); `addDays(isoDate: string, n: number): string`; `newIdempotencyKey(): string` (`crypto.randomUUID()`).
- `api/hooks.ts`: `useDoctors(filters)`, `useDoctor(id)`, `useSlots(id, date, excludeId?)` (`refetchInterval: 5000` while the tab is visible, `refetchOnWindowFocus`), `useBook()`, `useAppointments(when)`, `useAppointment(id)`, `useHistory(id)`, `useCancel()`, `useReschedule()`; mutations invalidate `['slots']`, `['appointments']`, `['doctors']`.
- Booking flow: choosing a slot opens a confirm dialog showing the time in the patient's zone (primary) and the doctor's zone; the idempotency key is created when the dialog opens and reused for every retry of that confirmation; `SLOT_TAKEN` → inline notice "Someone just booked that time. Here are the remaining slots." and slots refetch; success → toast "Appointment confirmed." and navigate to `/patient/appointments/:id`.

- [ ] **Step 1:** Failing tests: `time.test.ts` — `2027-01-18T10:00:00Z` → "Mon 18 Jan, 15:30" in Kolkata, "Mon 18 Jan, 10:00" in London, "Mon 18 Jan, 05:00" in New York; London summer `2027-07-01T09:00:00Z` → "10:00"; `todayIn('Asia/Kolkata', new Date('2027-01-11T20:00:00Z'))` → "2027-01-12"; `zoneCity`. `DoctorBookingPage.test.tsx` — slots render in patient time with the doctor's time secondary; confirm posts once with an idempotency key, and a retry after a network error re-sends the **same** key (Review Focus 3); a `SLOT_TAKEN` response shows the notice and refetches; empty day shows "No open times on this date"; past date shows "This date is in the past."
- [ ] **Step 2:** FAIL → implement → PASS (`npm test`, lint, typecheck). Commit `feat(frontend): find doctors and book with live slots`.

### Task 7: Frontend — my appointments, detail, cancel, reschedule, doctor list

**Files:** Create `frontend/src/features/patient/AppointmentsPage.tsx`, `frontend/src/features/patient/AppointmentPage.tsx`, `frontend/src/features/patient/ReschedulePage.tsx`, `frontend/src/features/patient/AppointmentPage.test.tsx`, `frontend/src/components/ConfirmDialog.tsx`. Modify `frontend/src/features/patient/PatientHome.tsx` (next 3 upcoming + "Find a doctor"), `frontend/src/features/doctor/DoctorHome.tsx` (upcoming bookings list: patient name, time in doctor's zone, patient's zone label), `frontend/src/app/routes.tsx`.

- [ ] **Step 1:** Failing tests: detail shows time in patient zone and "Doctor's time: … London"; cancel asks for confirmation, then shows "Appointment cancelled. The time is available again."; `CANCEL_WINDOW_CLOSED` message shown verbatim; `can_change=false` hides cancel/reschedule and explains the 2-hour rule; reschedule success navigates back to detail with a toast; reschedule `SLOT_TAKEN` keeps the original and shows "That time was just taken. Your original appointment is unchanged."; history list renders actions with actor names.
- [ ] **Step 2:** FAIL → implement → PASS. Commit `feat(frontend): appointment detail, cancel, reschedule and doctor bookings list`.

### Task 8: End-to-end scenarios, docs and Brain

**Files:** Create `frontend/e2e/booking.spec.ts`. Modify `docs/product/13-REQUIREMENTS-TRACEABILITY.md` (v2 rows), `docs/INDEX.md`, `README.md` (features so far).

- [ ] **Step 1:** `booking.spec.ts` (desktop + phone): Asha books Dr. Meera's first open slot on the next weekday → her detail shows Kolkata time; Meera signs in and sees the same booking with the London time (brief 03.1); Asha books Dr. Alex → both show correct times (03.2); race: Asha and Sam (two contexts) confirm the same slot → exactly one "Appointment confirmed", the other "Someone just booked that time" (brief 05); Asha cancels → slot reappears for Sam; Sam opens Asha's appointment URL → "Appointment not found". Tests reset state through `global-setup.ts` (truncate appointments/events/rate_limits).
- [ ] **Step 2:** Full verification: backend pytest + ruff + mypy; frontend test + lint + typecheck + build; `npm run e2e`. Update Brain docs. Commit `test(e2e): booking, cross-zone and race scenarios`; push.

---

## Next

Slice 3 (doctor: settings editor, blocks, week calendar, doctor cancel/reschedule with reason)
builds on `booking.py` (adds `cancel_by_doctor`, `reschedule_by_doctor`) and `availability.py`.
