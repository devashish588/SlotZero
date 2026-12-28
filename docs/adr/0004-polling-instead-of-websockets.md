# 4. Poll for changes instead of WebSockets

**Status:** Accepted, 2026-12-28

## Context

Slots and notifications should update while a page is open, but serverless functions don't hold long connections well.

## Decision

Pages ask again on a short timer and when the window regains focus. Booking always re-checks on the server, so an outdated page can't cause a wrong booking.

## Alternatives

- **WebSockets or server-sent events:** faster updates, but they need another service.

## Consequences

A taken slot can stay visible for a few seconds. Choosing it gives a clear message and fresh times.
