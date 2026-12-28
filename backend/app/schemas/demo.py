from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.common import Id, UtcDatetime


class DemoSessionRequest(BaseModel):
    persona: Literal["meera", "alex", "asha", "sam"]


class RaceRequest(BaseModel):
    doctor_id: Id


class RaceAttempt(BaseModel):
    name: str
    outcome: str
    ms: float


class RaceResponse(BaseModel):
    doctor_name: str
    start_at: UtcDatetime
    attempts: list[RaceAttempt]
    confirmed: int
    refused: int
