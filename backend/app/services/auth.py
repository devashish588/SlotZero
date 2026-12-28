"""Accounts and sessions. Functions flush but never commit: the caller owns the transaction."""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password, hash_token, new_token, verify_password
from app.db.models import SessionRecord, User
from app.domain.zones import ALLOWED_ZONES, is_allowed_zone


@dataclass(frozen=True)
class AuthUser:
    id: int
    full_name: str
    email: str
    role: str
    timezone: str
    sandbox_id: uuid.UUID | None
    csrf_token: str


def normalize_email(raw: str) -> str:
    return raw.strip().lower()


def _invalid_zone() -> AppError:
    return AppError(422, "INVALID_TIMEZONE", f"Choose one of: {', '.join(ALLOWED_ZONES)}.")


def _email_taken() -> AppError:
    return AppError(409, "EMAIL_TAKEN", "An account with that email already exists.")


def register_patient(
    db: Session, *, full_name: str, email: str, password: str, timezone: str, now: datetime
) -> User:
    if not is_allowed_zone(timezone):
        raise _invalid_zone()
    address = normalize_email(email)
    exists = db.scalar(select(User.id).where(func.lower(User.email) == address))
    if exists is not None:
        raise _email_taken()
    user = User(
        full_name=full_name.strip(),
        email=address,
        password_hash=hash_password(password),
        role="patient",
        timezone=timezone,
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(user)
    except IntegrityError as exc:  # lost a race with a concurrent registration
        raise _email_taken() from exc
    return user


def authenticate(db: Session, *, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(func.lower(User.email) == normalize_email(email)))
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def create_session(db: Session, *, user_id: int, now: datetime, days: int) -> tuple[str, str]:
    token, csrf = new_token(), secrets.token_urlsafe(24)
    db.add(
        SessionRecord(
            token_hash=hash_token(token),
            user_id=user_id,
            csrf_token=csrf,
            created_at=now,
            expires_at=now + timedelta(days=days),
        )
    )
    db.flush()
    return token, csrf


def user_for_token(db: Session, *, token: str, now: datetime) -> AuthUser | None:
    row = db.execute(
        select(User, SessionRecord.csrf_token, SessionRecord.expires_at)
        .join(SessionRecord, SessionRecord.user_id == User.id)
        .where(SessionRecord.token_hash == hash_token(token))
    ).first()
    if row is None:
        return None
    user, csrf, expires_at = row
    if expires_at <= now:
        return None
    return AuthUser(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        timezone=user.timezone,
        sandbox_id=user.sandbox_id,
        csrf_token=csrf,
    )


def delete_session(db: Session, *, token: str) -> None:
    db.execute(delete(SessionRecord).where(SessionRecord.token_hash == hash_token(token)))


def set_timezone(db: Session, *, user_id: int, zone: str) -> None:
    if not is_allowed_zone(zone):
        raise _invalid_zone()
    db.execute(update(User).where(User.id == user_id).values(timezone=zone))
