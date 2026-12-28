"""The one error type services raise; the API turns it into the standard error body."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Conflict:
    """A confirmed appointment that stands in the way of a schedule change."""

    id: int
    patient_name: str
    start_at: datetime
    end_at: datetime


class AppError(Exception):
    def __init__(
        self, status: int, code: str, message: str, conflicts: Sequence[Conflict] | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.conflicts = conflicts
