# v1 to v2 parity checklist

The PRD keeps `slotzero-mvp/` until every kind of scenario in v1's suite (63 test functions,
175 cases) has a v2 test. Checked by reading both test lists on 2026-12-28.

| v1 scenario | v2 tests |
|---|---|
| Working hours: split shifts, closed days, overlaps, bad input | `unit/test_scheduling.py`, `test_doctor_api.py` (`invalid_hours`) |
| Slots fit inside a range; adjacency; blocks; past times | `unit/test_scheduling.py`, `unit/test_scheduling_properties.py`, `test_availability.py` |
| Clock-change gaps and repeats refused, all three zones | `unit/test_zones.py`, `unit/test_transitions.py`, `test_doctor_api.py` |
| Naive, malformed and extreme times refused | `test_appointments_api.py`, `test_doctor_api.py`, `test_app_basics.py` |
| Anonymous, expired and invalid sessions | `test_auth_api.py`, `test_auth_service.py` |
| Roles, ownership, private views, CSRF | `test_roles.py`, `test_appointments_api.py`, `test_doctor_api.py` |
| Registration, email case, database constraints | `test_auth_api.py`, `test_schema_constraints.py` |
| Hours, zone or block changes never drop a booking; the clash is named | `test_doctor_api.py` |
| Same instant on both dashboards | `test_appointments_api.py`, `booking.spec.ts` |
| Repeated requests don't duplicate | `test_booking_service.py`, `test_races.py` |
| The database alone refuses overlaps, on insert and update | `test_races.py`, `test_schema_constraints.py`, `test_parity.py` |
| Booking race on separate connections | `test_races.py` (50 patients), [load test](V2-LOAD-TEST.md) (over HTTP) |
| Cancel and move racing on one booking | `test_races.py` |
| A stuck lock gives a clear answer | `test_parity.py` |
| Failed history write rolls back a booking, cancel or move | `test_parity.py` |
| Two-hour cutoff, exact boundary | `unit/test_policies.py`, `test_booking_service.py` |
| Failed reschedule keeps the original | `test_booking_service.py`, `test_doctor_api.py` |
| Changing zone changes the display only | `test_auth_api.py`, `Layout.test.tsx`, `lib/time.test.ts` |
| Patient-local date filter and calendar bounds | `test_availability.py`, `test_doctors_api.py` |
| Empty states | Frontend page tests |
| Demo accounts, restart-safe seed | `test_seed.py`, `test_reset_demo.py` |

Not carried over because v2 doesn't have the feature: the pre-v1 schedule form format, the SQLite
triggers and the server-rendered page checks.
