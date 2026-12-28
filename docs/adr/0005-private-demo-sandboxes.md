# 5. Give each visitor a private demo

**Status:** Accepted, 2026-12-28

## Context

With one shared demo, a visitor who closes Dr. Meera's hours breaks it for everyone.

## Decision

"Try the demo" creates a private copy of the doctors and patients for 24 hours, tied to a random token in a cookie. Expired copies are deleted when new ones are made.

## Alternatives

- **A shared demo with a nightly reset:** broken until the reset.
- **A read-only demo:** can't show the booking flow.

## Consequences

Every query that lists or opens a doctor must stay inside the visitor's sandbox; tests cover this. Creation is limited per IP address.
