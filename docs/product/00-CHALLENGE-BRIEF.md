# MedaVida SlotZero Challenge — Rules Reference

**Source:** "SlotZero Participant Brief" (MedaVida intern hackathon, 5 pages), supplied by the
user on 2026-12-28. The PDF itself is not committed because it is a third-party document. This
file restates its requirements, numbered as in the brief, so that requirements and tests can be
traced. **If this file and the PDF disagree, the PDF wins.**

## 01 The problem

Dr. Meera runs a clinic in London. She offers 30-minute consultations and also takes breaks and
days off. Patients in India and the US want to book her online. Today her team handles
appointments by hand, which causes three problems:

- Two patients sometimes pick the same slot.
- Cancelled appointments stay blocked.
- People arrive at the wrong time because their calendars show different time zones.

**Task:** build a working website where doctors control their schedules and patients can book,
cancel or reschedule safely. It must **never confirm two overlapping appointments for the same
doctor**. Every user must see **only the information and actions allowed for their role**.

| Person | Role | Time zone | Needs |
|---|---|---|---|
| Dr. Meera | Doctor | Europe/London | Set hours, block time, see the patients booked with her |
| Dr. Alex | Doctor | America/New_York | Manage a separate schedule and separate bookings |
| Asha | Patient | Asia/Kolkata | Find a doctor; book and manage only her own appointments |
| Sam | Patient | America/New_York | Book the same doctors and see correct local times |

These are example accounts for testing. Users must be able to create or edit the relevant
schedules and bookings. Do **not** hardcode these appointments or slot results.

## 02 Scheduling rules

| Rule | Required behaviour |
|---|---|
| Doctor hours | A doctor sets working days and time ranges, for example 09:00–12:00 and 13:00–17:00. |
| Appointment length | 15, 30 and 60 minutes are supported. A slot must fit entirely inside working hours. |
| Blocked time | Doctors can block breaks, holidays or unavailable periods. Existing bookings must not silently disappear. |
| Conflicts | One doctor's appointments cannot overlap. 10:00–10:30 and 10:30–11:00 are both allowed. |
| Cancellation | Patients can cancel up to 2 hours before the appointment. Cancelled slots become available again. |
| Rescheduling | Check the new slot before changing the booking. If the check fails, the original appointment stays intact. |
| Repeated requests | Submitting the same booking twice must not create duplicate appointments. |
| History | Keep a basic record of who booked, cancelled or rescheduled, and when. |

## 03 Time zones: exactly three

Support `Asia/Kolkata`, `Europe/London` and `America/New_York`, using those IANA names:

- Doctors define working hours in their own local time.
- Appointments are stored as UTC instants.
- Patients see the same booking in their own local time, with the zone labelled.

Demonstrate:

1. Asha (`Asia/Kolkata`) books Dr. Meera (`Europe/London`). Both dashboards show the same
   appointment at the correct local times.
2. Asha books Dr. Alex (`America/New_York`). Both users see the correct local times.
3. London or New York daylight-saving changes are handled correctly:
   - Reject local times that don't exist.
   - Document how ambiguous local times are handled.
   - Don't use fixed UTC offsets in place of IANA zones.

## 04 The website must

1. Provide doctor and patient login with separate dashboards. Enforce roles on the server, not
   only by hiding UI buttons.
2. Let patients browse doctors, filter by name, specialization and availability, book open
   slots and view only their own appointments.
3. Let doctors set working hours, appointment length and blocked periods. Doctors see all
   bookings with them, but not another doctor's bookings.
4. Generate available slots from doctor hours, blocked periods and active bookings. Don't
   hardcode availability.
5. Re-check every booking on the backend. If two patients try to take the same slot at once,
   only one may succeed.
6. Let patients cancel or reschedule their own bookings within the rules, and protect the
   original booking if rescheduling fails.
7. Show useful empty, loading, confirmation and error states. Reject past times, invalid dates,
   unauthorised requests and unavailable slots.
8. Keep the website usable on a phone. A patient should quickly see their next appointment and
   its local time; a doctor should quickly see the day's bookings.

**What "working" means:**

- Judges can log in as a doctor and as a patient and complete a real booking workflow.
- Changing working hours or cancelling a booking changes the available slots.
- A backend check prevents double booking and unauthorised access, even if a request is
  modified by hand.
- The three required time zones display consistent appointment instants.
- The website doesn't crash on invalid input, and it explains failed actions in plain language.

## 05 What happens when things go wrong

The website should also handle other edge cases beyond these examples.

| Situation | Expected result |
|---|---|
| Asha and Sam click the same slot together | Only one booking succeeds; the other sees that the slot is taken. |
| Asha tries to cancel Sam's booking by changing the URL or ID | The server denies access, and no private data is exposed. |
| A patient cancels less than 2 hours before the start | Rejected with a clear policy message. |

## 06 Submission and rules (hackathon only)

These were due on the hackathon day and apply to the v1 submission:

- Source code (.zip) with a README.
- A deployed link with demo access for both roles.
- At most 8 PDF slides.
- A 2–3 minute demo video.
- A LinkedIn post.

**Rules:**

- Solo work.
- An original build.
- No real personal, patient, business or customer data, and no exposed keys or passwords.
- A code freeze after the deadline.

v2 keeps the "no real data" and "no exposed secrets" rules. The code-freeze rule is respected by
leaving the judged submission (`master`, tag `hackathon-submission`) untouched.
