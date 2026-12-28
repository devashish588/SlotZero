from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, StringConstraints

from app.schemas.common import Id, UtcDatetime, storable


class Proposal(BaseModel):
    """Something the patient can confirm. Confirming calls the ordinary endpoints."""

    kind: Literal["book", "cancel", "reschedule"]
    doctor_id: int
    doctor_name: str
    doctor_timezone: str
    appointment_id: int | None
    start_at: UtcDatetime
    end_at: UtcDatetime
    current_start_at: UtcDatetime | None


class AssistantRequest(BaseModel):
    conversation_id: Id | None
    message: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
        AfterValidator(storable),
    ]


class AssistantResponse(BaseModel):
    conversation_id: int
    reply: str
    proposals: list[Proposal]


class AssistantStatus(BaseModel):
    available: bool
