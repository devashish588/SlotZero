# 6. The assistant proposes, the person confirms

**Status:** Accepted, 2026-12-28

## Context

An assistant that books directly would make a language model part of the booking guarantee.

## Decision

The assistant's change tools run the real booking code and always roll back. The patient gets a card, and Confirm calls the ordinary API as that patient.

## Alternatives

- **Let the model book:** quicker, but a misread date becomes a real appointment.
- **Store proposals in a table:** more to maintain, and everything is checked again at confirmation anyway.

## Consequences

Misleading text can cause a wrong suggestion, not a wrong booking. Booking takes one extra click. Tests use a stand-in for Claude; it hasn't been run against the real API yet.
