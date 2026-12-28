"""Booking policy rules from the brief, kept in one place."""

from __future__ import annotations

from datetime import datetime, timedelta

PATIENT_CHANGE_CUTOFF = timedelta(hours=2)
MAX_DAYS_AHEAD = 90  # patients can book up to this many days ahead (their local calendar)
CANCEL_REASON_MIN = 3
CANCEL_REASON_MAX = 300


def patient_can_change(start: datetime, now: datetime) -> bool:
    """Patients may cancel or reschedule until 2 hours before the start."""
    return start - now >= PATIENT_CHANGE_CUTOFF
