# SlotZero — Requirements Traceability Matrix

Source of requirements: [00-CHALLENGE-BRIEF.md](00-CHALLENGE-BRIEF.md). Updated as each slice
lands. "Implemented (v2)" means code and a passing automated test exist on this branch.

| Brief item | v2 implementation | Evidence | Status |
|---|---|---|---|
| 04.1 Login, separate dashboards, roles on the server | `/api/v1/auth/*`, role dependencies, React role guards | `test_auth_api.py`, `test_roles.py`, `LoginPage.test.tsx`, e2e smoke | Implemented (v2, slice 1) |
| 04.2 Browse, filter by name/specialization/availability, book, view only own | `services/doctors.py`, `services/appointments.py`, patient pages | `test_doctors_api.py`, `test_appointments_api.py`, `booking.spec.ts` | Implemented (v2, slice 2) |
| 04.4 Slots generated from hours, blocks and bookings | `services/availability.py`, `domain/scheduling.py` | `test_availability.py`, property test | Implemented (v2, slice 2) |
| 04.5 / 05 Backend re-check; one winner in a race | `services/booking.py`, doctor lock, `appointments_no_overlap` | `test_races.py`, `booking.spec.ts` race, [load test](../verification/V2-LOAD-TEST.md) | Implemented (v2, slice 2) |
| 02 Conflicts: no overlap, adjacency allowed | Exclusion constraint; half-open `overlaps()` | `test_schema_constraints.py`, `test_booking_service.py` | Implemented (v2, slice 2) |
| 02 Repeated requests | Idempotency key, reused by the UI on retry | `test_races.py`, `DoctorBookingPage.test.tsx` | Implemented (v2, slice 2) |
| 02 Cancellation ≥ 2 h; slot freed | `cancel_by_patient` | `test_booking_service.py` (exact boundary), `booking.spec.ts` | Implemented (v2, slice 2) |
| 02 Rescheduling checks first; original intact | `reschedule_by_patient` | `test_booking_service.py`, `AppointmentPage.test.tsx` | Implemented (v2, slice 2) |
| 02 History | `appointment_events`, history on the appointment page | `test_appointments_api.py` | Implemented (v2, slice 2) |
| 03.1, 03.2 Asha with Meera / Alex, correct times for both | UTC storage, `lib/time.ts` in the profile zone | `booking.spec.ts` (both pairs), `time.test.ts` | Implemented (v2, slice 2) |
| 03.3 DST handled, gaps rejected, folds documented | `domain/zones.py` (ambiguous local times are rejected, not guessed), `ClockChangeNotes.tsx` | `test_zones.py`, `test_transitions.py`, DST slot tests, `shared.test.tsx` | Implemented (v2, slices 1 and 4) |
| 05 Another patient's appointment | 404 with no data | `test_appointments_api.py`, `booking.spec.ts` | Implemented (v2, slice 2) |
| 04.7 Useful states, plain errors, invalid input | One error body; loading, empty, error and confirm states | `test_app_basics.py`, `test_review_fixes.py`, page tests | Implemented (v2, all slices) |
| 04.8 Usable on a phone; next appointment and today's bookings quickly | `NextAppointmentCard.tsx`, `DoctorHome.tsx`, responsive layout | `shared.test.tsx`, e2e on a Pixel 7 profile | Implemented (v2, slices 2–4) |
| 02 Doctor hours, several ranges; 15/30/60 minutes | `services/schedule.py`, `HoursEditor.tsx` | `test_doctor_api.py`, `hours.test.ts`, `doctor.spec.ts` | Implemented (v2, slice 3) |
| 02 Blocked time; bookings never silently disappear | Clashing changes are refused and the bookings listed; doctor lock | `test_doctor_api.py`, `test_races.py` (bookings against an hours change), `doctor.spec.ts` | Implemented (v2, slice 3) |
| 04.3 Doctors set hours, length and blocks; see only their own bookings | `/api/v1/doctor/*`, calendar and today pages | `test_doctor_api.py`, `doctor.test.tsx` | Implemented (v2, slice 3) |
| Beyond the brief: demo, race, notifications, assistant | `services/{sandbox,race,notifications,assistant}.py` | `test_demo_api.py`, `test_notifications_api.py`, `test_assistant_api.py`, `demo.spec.ts` | Implemented (v2, slices 4–6); the assistant is not yet run against the real API |
| Accessibility on the main pages | Labels, focus, contrast, reduced motion | `a11y.spec.ts` (axe-core, desktop and phone) | Implemented (v2, slice 7) |

The matrix for the hackathon version is in [docs/v1](../v1/product/13-REQUIREMENTS-TRACEABILITY.md).
