from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator

from app.domain.zones import ALLOWED_ZONES, is_allowed_zone
from app.schemas.common import SafeStr

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _check_zone(value: str) -> str:
    if not is_allowed_zone(value):
        raise ValueError(f"choose one of {', '.join(ALLOWED_ZONES)}")
    return value


class RegisterRequest(BaseModel):
    full_name: SafeStr = Field(min_length=2, max_length=80)
    email: SafeStr = Field(max_length=254)
    password: SafeStr = Field(min_length=10, max_length=200)
    timezone: str

    @field_validator("full_name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("enter at least 2 characters")
        return value

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        if not _EMAIL.match(value.strip()):
            raise ValueError("enter a valid email address")
        return value

    _zone = field_validator("timezone")(_check_zone)


class LoginRequest(BaseModel):
    email: SafeStr = Field(max_length=254)
    password: SafeStr = Field(max_length=200)


class TimezoneRequest(BaseModel):
    timezone: str

    _zone = field_validator("timezone")(_check_zone)


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    timezone: str
    is_demo: bool


class MeResponse(BaseModel):
    user: UserOut
    csrf_token: str
