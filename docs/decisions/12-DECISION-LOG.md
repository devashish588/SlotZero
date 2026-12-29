# SlotZero — Architecture Decision Log

This log records current decisions and makes assumptions explicit. Status describes the current MVP, not a claim of production approval.

## ADR-001 — Two user-facing portals; no admin dashboard

**Status:** Accepted for MVP  
**Decision:** Deliver doctor and patient portals only. Doctor identities are provisioned by seed data or an operator CLI utility.  
**Reason:** The challenge requires doctors to manage schedules and patients to book; a separate admin UI is not required to demonstrate that workflow.  
**Consequence:** No public doctor registration or in-app doctor approval exists.

## ADR-002 — Seed doctor identities, not schedules or appointments

**Status:** Accepted for MVP  
**Decision:** Seed Dr. Meera and Dr. Alex accounts, but leave weekly schedules empty and do not seed appointments or slot results.  
**Reason:** The participant brief says example accounts are for testing and asks the site to let users create/edit schedules and bookings; slot results must not be hardcoded.  
**Consequence:** Doctor must configure hours before a patient can book.

## ADR-003 — Patient role is assigned by server

**Status:** Accepted for MVP  
**Decision:** Public registration always inserts role `patient`.  
**Reason:** Prevent role escalation by a modified client request.  
**Consequence:** New doctors must be provisioned out-of-band by operator.

## ADR-004 — Weekly local working hours; UTC appointment instants

**Status:** Accepted for MVP  
**Decision:** Store recurring hours as local wall-clock ranges keyed by weekday, interpreted in the doctor's IANA zone. Store actual appointments/blocks as UTC instants.  
**Reason:** Doctor availability is defined in the doctor's location; a booking must represent one instant everywhere.  
**Consequence:** Convert at boundaries; never store a fixed UTC offset as a substitute for an IANA zone.

## ADR-005 — Reject DST gaps and folds

**Status:** Accepted for MVP  
**Decision:** Reject nonexistent and ambiguous local wall times.  
**Reason:** Simple and deterministic behaviour avoids accidentally assigning the wrong instant.  
**Consequence:** Users must select another time; a future UX could present both folds explicitly.

## ADR-006 — Half-open appointment intervals

**Status:** Accepted for MVP  
**Decision:** Represent interval occupancy as `[start, end)`.  
**Reason:** Adjacent consultations can meet exactly at a boundary without overlapping.  
**Consequence:** Overlap predicate is `existing_start < new_end AND existing_end > new_start`.

## ADR-007 — SQLite transactional guard for the hackathon MVP

**Status:** Accepted for single-instance MVP only  
**Decision:** Use SQLite WAL, `BEGIN IMMEDIATE`, application-level recheck, DB overlap triggers and patient/idempotency uniqueness.  
**Reason:** No Docker or external database is required for the local demo; all data can be stored in one local DB file.  
**Consequence:** SQLite serializes writes and is not the recommended horizontally scaled production database. Migrate to PostgreSQL with a range exclusion constraint before multi-instance deployment.

## ADR-008 — Atomic reschedule updates same appointment

**Status:** Accepted for MVP  
**Decision:** Validate replacement slot and update the existing appointment row plus audit event inside one transaction.  
**Reason:** Failed reschedules must preserve the current booking and history continuity.  
**Consequence:** Appointment ID remains stable across reschedules.

## ADR-009 — Apply two-hour cutoff to rescheduling

**Status:** Assumption requiring product confirmation  
**Decision:** MVP applies the two-hour cutoff to both cancellation and rescheduling.  
**Reason:** A conservative and consistent initial policy.  
**Important:** The challenge explicitly states a two-hour cutoff for cancellation; it does not clearly prescribe the same cutoff for rescheduling. Confirm with challenge owner/product decision-maker if possible.

## ADR-010 — Reject schedule/block changes that conflict with confirmed bookings

**Status:** Accepted for MVP  
**Decision:** Do not silently cancel or hide existing appointments. Reject a conflicting schedule update or block request.  
**Reason:** Preserve user trust and existing commitments.  
**Consequence:** Doctor must resolve affected bookings before changing that availability.

## ADR-011 — Server-rendered pages for the challenge

**Status:** Accepted for MVP  
**Decision:** Use FastAPI + Jinja2 forms and redirects, with minimal vanilla JS/CSS.  
**Reason:** One deployable service and smaller frontend/backend integration surface.  
**Consequence:** No public JSON business API or independent SPA is provided.

## ADR-012 — Known date-filter semantics need refinement

**Status:** Open follow-up  
**Decision so far:** Doctor detail calendar date is doctor-local. Patient dashboard availability filter forwards one date string to each doctor's slot generator.  
**Risk:** A patient-local date may differ from a doctor's local calendar date near date boundaries.  
**Next:** Clarify product semantics (patient-local search date vs doctor-local appointment date) and convert per doctor or label the filter explicitly. See Known Limitations.

## ADR-013 — v2: React SPA over a versioned FastAPI JSON API (supersedes ADR-011 for v2)

**Status:** Accepted by the user, 2026-12-28
**Decision:** v2 replaces the Jinja pages with a React + TypeScript single-page app calling `/api/v1`.
**Reason:** Portfolio goal (full-stack), typed API contract, independent frontend testing.
**Consequence:** All pages are rebuilt and page-level tests are rewritten. v1 stays in the tag `hackathon-submission` and in `slotzero-mvp/` until parity. See [v2 PRD](../product/16-PRD-SLOTZERO-V2.md).

## ADR-014 — v2: PostgreSQL exclusion constraint + per-doctor advisory lock

**Status:** Accepted, 2026-12-28
**Decision:** Confirmed appointments carry `EXCLUDE USING gist (doctor_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&)`. Every write to one doctor's calendar takes `pg_advisory_xact_lock(doctor_id)` first.
**Reason:** v1's SQLite-in-`/tmp` on Vercel can't guarantee no double booking across serverless instances. The lock serializes per-doctor checks; the constraint is the database-level backstop.
**Consequence:** Conflicts return `SLOT_TAKEN` whether the slot check or the constraint catches them; two concurrency tests prove each layer separately.

## ADR-015 — v2: Private demo sandboxes per visitor

**Status:** Accepted (builder's call, flagged to the user), 2026-12-28
**Decision:** "Try as" buttons give each visitor a 24-hour private copy of the demo personas.
**Reason:** On a public portfolio link, one visitor's edits (e.g. closing Dr. Meera's hours) would break the demo for everyone else.
**Consequence:** `users.sandbox_id`; patients see only doctors in their own sandbox; lazy cleanup of expired sandboxes.

## ADR-016 — v2: AI assistant proposes, a person confirms

**Status:** Accepted by the user (feature), design is the builder's call, 2026-12-28
**Decision:** The assistant (Claude Opus 5.6, Messages API, manual tool loop in the backend) can read and propose but never write. Bookings, cancellations and reschedules happen only when the patient clicks Confirm, through the normal API.
**Reason:** Keeps every brief guarantee and the authorization model unchanged; limits prompt-injection impact; satisfies the human-in-the-loop requirement.
**Consequence:** Server-stored, append-only conversations; proposal records; per-user and daily rate caps.

## ADR-017 — v2: Patient-facing dates are patient-local (resolves ADR-012 for v2)

**Status:** Accepted (builder's call), 2026-12-28
**Decision:** Every date a patient picks is a date in the patient's own zone; slots are listed in patient time with the doctor's time second.

## ADR-018 — v2: Routers own transactions; no repositories layer (amends PRD F2)

**Status:** Accepted (builder's call, found in code review, flagged to the user), 2026-12-28
**Decision:** Each write request opens one `unit_of_work` in its router. Services run SQLAlchemy queries directly, call `flush()` and never `commit()`. There is no separate repositories package.
**Reason:** One commit point per request keeps lock, re-check, write and error mapping in one transaction, and composes across services; a repository layer would add indirection without a second database to hide.
**Consequence:** The domain package stays free of FastAPI and SQLAlchemy (F2's acceptance criterion still holds).

## ADR-019 — v2: One patient can't hold two overlapping appointments

**Status:** Accepted (builder's call, raised in code review, flagged to the user), 2026-12-28
**Decision:** Booking or moving is refused with `PATIENT_BUSY` when the patient already has a confirmed appointment overlapping that time, even with another doctor.
**Reason:** The brief only forbids overlaps per doctor, but nobody can attend both and one doctor's time is wasted.
**Consequence:** Bookings take a second advisory lock for the patient, always after the doctor's lock, so the two can't deadlock. When a doctor moves a booking, the message says only that the patient is busy, not with whom.

## ADR-020 — v2: Moves keep the booked length; time off keeps its local time

**Status:** Accepted, 2026-12-28
**Decision:** A moved appointment keeps the length it was booked with, even if the doctor's length has changed. When a doctor changes zone, upcoming time off keeps its wall-clock times in the new zone, and the change is refused if that lands on a booking.
**Reason:** Silent changes to a patient's appointment, or a day off that slides and becomes bookable, break trust.

## ADR-021 — v2: Assistant proposals are dry runs (amends PRD F17 and ADR-016)

**Status:** Accepted (builder's call, flagged to the user), 2026-12-28
**Decision:** The assistant's propose tools run the real booking code in a transaction that is always rolled back. The confirmation card calls the ordinary endpoints. There is no `assistant_proposals` table and no endpoint for reading old chats.
**Reason:** Every booking rule applies without being written twice, and no path from the model can commit a change. The ordinary endpoints re-check everything on confirmation, so stored proposals would add nothing.
**Consequence:** A chat lasts as long as its page. Proposing briefly takes the same locks as a real booking.

## ADR-022 — v2: Assistant limits also count by address, and a turn has 55 seconds (amends PRD F17)

**Status:** Accepted (builder's call, raised in code review, flagged to the user), 2026-12-28
**Decision:** Besides 20 messages an hour per patient, one internet address gets 30 an hour and 60 a day. The shared daily cap counts only messages that reach the model. A whole turn, all model calls included, has 55 seconds, with no automatic retries.
**Reason:** Demo accounts are free, so one script could use up everyone's daily limit without a single model call. Automatic retries could wait far past the hosting time limit.
**Consequence:** People behind one shared address share its allowance. A long request can time out; the message is kept so it can be resent.

## ADR-023 — v2: Vercel builds apply database migrations

**Status:** Accepted by the user, 2026-12-29
**Decision:** Each Vercel build runs the migrations before deploying. This replaces the GitHub Actions job, which needed its own copy of `DATABASE_URL`.
**Reason:** One place to keep the database address, and a missing one now fails loudly instead of being skipped.
**Consequence:** Migrations run while the previous version is still serving, so each must work with both versions. A lock makes simultaneous builds take turns. Preview and Production should use separate Neon branches once both run v2.
