# SlotZero v2 — Slice 3: Doctor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Doctors control their weekly hours, appointment length, zone and blocked time, see their week, and can cancel or move a booking with a reason, without any booking silently disappearing.

**Architecture:** `services/schedule.py` (settings, blocks, calendar) and doctor variants in `services/booking.py`, exposed in `api/v1/doctor.py`. Conflicts travel in the standard error body. The frontend adds a schedule page, a week calendar with a phone day list, and an appointment panel.

**Tech Stack:** as slices 1–2; no new dependencies.

**Spec:** `docs/product/16-PRD-SLOTZERO-V2.md` (F7, F8, F9, §6.3, §6.6); brief 02 and 04.3.

## Global Constraints

- Slices 1–2 constraints still bind. Every write here takes `lock_doctor` first.
- Saving hours or a block that clashes with a confirmed appointment ending after `now` changes nothing and returns 409 with `error.conflicts: [{id, patient_name, start_at, end_at}]`.
- Doctor cancel and reschedule: only future confirmed appointments on their own calendar, reason 3–300 characters after trimming, no 2-hour cutoff.
- Hours are `HH:MM`, 00:00–23:59, in the doctor's zone. Ranges may touch but not overlap.

## Review Focus

1. Changing only the zone while bookings exist is a clash too, and `PATCH /me` can't bypass the check. → Task 1.
2. A block whose start or end falls in a DST gap or fold → 422 naming the problem. → Task 1.
3. A block ending exactly when a booking starts is allowed. → Task 1.
4. A doctor acting on another doctor's appointment, block or slots → 404. → Tasks 1, 2.
5. A booking and an hours change at the same moment never leave a booking outside hours. → Task 2.

### Task 1: Schedule service and API

**Files:** Create `backend/app/services/schedule.py`, `backend/app/schemas/doctor.py`, `backend/app/api/v1/doctor.py`, `backend/tests/integration/test_doctor_api.py`. Modify `core/errors.py`, `api/middleware.py`, `schemas/common.py`, `api/v1/auth.py`, `api/v1/__init__.py`.

**Interfaces:** `AppError(status, code, message, conflicts: list[Conflict] | None = None)`; `Conflict(id, patient_name, start_at, end_at)`. Routes: `GET|PUT /doctor/settings` `{timezone, consultation_minutes, hours: [{weekday, start, end}]}`; `GET|POST /doctor/blocks` (`{start_local, end_local, label}`, naive `YYYY-MM-DDTHH:MM` in the doctor's zone); `DELETE /doctor/blocks/{id}` → 204; `GET /doctor/calendar?from&to` (doctor-local dates, at most 31 days) → `{timezone, appointments, blocks, hours}`. Codes: `SCHEDULE_CONFLICT`, `BLOCK_CONFLICT`, `INVALID_HOURS`, `INVALID_BLOCK`, `INVALID_LOCAL_TIME`, `USE_DOCTOR_SETTINGS`.

- [ ] Failing tests for each rule above, plus: saved hours change the slots patients see; overlap in one day → 422; removing a block restores its slots; a patient → 403.
- [ ] Implement → PASS. Commit.

### Task 2: Doctor cancels and reschedules

**Files:** Modify `backend/app/services/booking.py`, `api/v1/doctor.py`, `tests/integration/test_doctor_api.py`, `tests/concurrency/test_races.py`.

**Interfaces:** `cancel_by_doctor(db, *, doctor, appointment_id, reason, now)`; `reschedule_by_doctor(db, *, doctor, appointment_id, new_start_at, reason, now)`; routes `GET /doctor/appointments/{id}/slots?date` (doctor-local), `POST /doctor/appointments/{id}/cancel {reason}`, `POST /doctor/appointments/{id}/reschedule {start_at, reason}`; codes `ALREADY_CANCELLED`, `NOT_CONFIRMED`, `ALREADY_STARTED`.

- [ ] Failing tests: allowed 30 minutes before; the patient sees the reason and the history names the doctor; short reason → 422; other doctor → 404; taken slot keeps the original; 20 bookings racing an hours change leave no booking outside hours.
- [ ] Implement → PASS. Commit.

### Task 3: Frontend

**Files:** Create `frontend/src/features/doctor/{SchedulePage,HoursEditor,BlocksPanel,WeekCalendar,AppointmentPanel}.tsx`, `hours.ts`, and tests. Modify `DoctorHome.tsx`, `routes.tsx`, `Layout.tsx`, `api/hooks.ts`, `api/client.ts` (`ApiError.conflicts`), `app.css`.

- [ ] Failing tests: overlap and end-before-start flagged before saving; a conflict lists the affected bookings; the calendar places a booking on the right day in the doctor's zone; cancelling needs a reason.
- [ ] Implement → PASS, lint, types. Commit.

### Task 4: E2E and Brain

- [ ] `doctor.spec.ts`: a doctor closes a day → the patient sees no slots; a block over a booking lists it; the doctor cancels with a reason → the patient sees it. Update traceability and index. Full verification, commit, push.
