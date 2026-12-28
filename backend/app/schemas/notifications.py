from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Id, UtcDatetime


class NotificationOut(BaseModel):
    id: int
    appointment_id: int
    action: Literal["booked", "cancelled", "rescheduled"]
    actor_name: str
    old_start_at: UtcDatetime | None
    new_start_at: UtcDatetime | None
    reason: str | None
    created_at: UtcDatetime
    read: bool


class NotificationsResponse(BaseModel):
    unread: int
    items: list[NotificationOut]


class MarkReadRequest(BaseModel):
    """``ids: null`` marks everything read."""

    ids: list[Id] | None = Field(max_length=100)


class TransitionOut(BaseModel):
    at: UtcDatetime
    date: str
    local_before: str
    local_after: str
