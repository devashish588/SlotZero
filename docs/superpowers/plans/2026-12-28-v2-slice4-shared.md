# SlotZero v2 — Slice 4: Shared Features Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Each side hears about the other's changes, a patient sees their next appointment at a glance, appointments export to any calendar, and clock changes are visible.

**Architecture:** A notification points at an `appointment_events` row, so its text is always built in the reader's own zone. `domain/zones.py` gains `transitions()`. The `.ics` file is built by a small pure function.

**Tech Stack:** as before; no new dependencies.

**Spec:** `docs/product/16-PRD-SLOTZERO-V2.md` F12, F16, F19, F21; brief 03.3 and 04.8.

## Global Constraints

- Notifications are written in the same transaction as the event, for the other party only.
- `.ics`: confirmed appointments only, for that appointment's patient or doctor; UTC `DTSTART`/`DTEND`; stable `UID`; CRLF line endings; text escaped and folded at 75 octets.
- Transitions come from IANA data, never hard-coded dates.

## Review Focus

1. A reader never sees or marks someone else's notification. → Task 1.
2. Names with commas, semicolons, newlines or non-ASCII produce a valid `.ics`. → Task 1.
3. A refused change creates no notification. → Task 1.
4. The countdown and zones stay right across a clock change. → Task 2.
5. Kolkata has no transitions, so it shows no note. → Tasks 1, 2.

### Task 1: Backend

**Files:** migration `0002_notifications.py`; `db/models.py`; `services/{booking,notifications,ics}.py`; `domain/zones.py`; `schemas/notifications.py`; `api/v1/{notifications,time,appointments}.py`; tests `unit/test_transitions.py`, `unit/test_ics.py`, `integration/test_notifications_api.py`.

**Interfaces:** `Transition(at, before_offset_minutes, after_offset_minutes, local_before, local_after)`; `transitions(zone, start, end) -> list[Transition]`; `appointment_ics(...) -> str`; `GET /notifications` → `{unread, items}` (latest 30); `POST /notifications/read {ids: list[int] | null}`; `GET /appointments/{id}/calendar.ics`; `GET /time/transitions?zone&from&to` (at most 400 days).

- [ ] Failing tests → implement → PASS → commit.

### Task 2: Frontend

**Files:** `components/{NotificationBell,ClockChangeNote}.tsx`, `features/patient/NextAppointmentCard.tsx`, `lib/countdown.ts`, and tests; wire into `Layout`, `PatientHome`, `SlotPicker`, `CalendarPage` and `AppointmentPage`.

- [ ] Failing tests → implement → PASS → commit.

### Task 3: E2E and Brain

- [ ] A doctor's cancellation reaches the patient's bell; the `.ics` downloads. Update traceability and index; full check; push.
