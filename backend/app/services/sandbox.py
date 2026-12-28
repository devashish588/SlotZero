"""Private demo copies. Each visitor gets their own doctors and patients for 24 hours, so
nobody can spoil the demo for anyone else (ADR-015)."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import UNUSABLE_PASSWORD, hash_token, new_token
from app.db.models import Doctor, RateLimit, Sandbox, SessionRecord, User
from app.db.queries import weekly_hour_rows
from app.demo.personas import PERSONAS

LIFETIME = timedelta(hours=24)
CLEANUP_BATCH = 20


def find(db: Session, *, token: str | None, now: datetime) -> Sandbox | None:
    if not token:
        return None
    return db.scalar(
        select(Sandbox).where(Sandbox.token_hash == hash_token(token), Sandbox.expires_at > now)
    )


def clean_up(db: Session, *, now: datetime) -> None:
    """Delete some expired rows. Runs when sandboxes are made, so no scheduled job is needed."""
    expired = select(Sandbox.id).where(Sandbox.expires_at <= now).limit(CLEANUP_BATCH)
    db.execute(delete(Sandbox).where(Sandbox.id.in_(expired)))  # cascades to everything inside
    db.execute(delete(SessionRecord).where(SessionRecord.expires_at <= now))
    db.execute(delete(RateLimit).where(RateLimit.window_start < now - timedelta(days=2)))


def email_for(key: str, sandbox_id: uuid.UUID) -> str:
    return f"{key}.{sandbox_id.hex}@sandbox.slotzero.demo"


def create(db: Session, *, now: datetime) -> tuple[Sandbox, str]:
    """A new sandbox with every persona, and the secret token that opens it."""
    token = new_token()
    sandbox = Sandbox(token_hash=hash_token(token), created_at=now, expires_at=now + LIFETIME)
    db.add(sandbox)
    db.flush()
    people = {
        p.key: User(
            full_name=p.full_name,
            email=email_for(p.key, sandbox.id),
            password_hash=UNUSABLE_PASSWORD,
            role=p.role,
            timezone=p.timezone,
            sandbox_id=sandbox.id,
            created_at=now,
        )
        for p in PERSONAS
    }
    db.add_all(people.values())
    db.flush()
    doctors = [p for p in PERSONAS if p.role == "doctor"]
    db.add_all(
        Doctor(
            user_id=people[p.key].id,
            specialization=p.specialization or "General Practice",
            bio=p.bio,
            consultation_minutes=p.minutes,
        )
        for p in doctors
    )
    db.flush()
    for p in doctors:
        db.add_all(weekly_hour_rows(people[p.key].id, p.hours or {}))
    db.flush()
    return sandbox, token


def person(db: Session, *, sandbox_id: uuid.UUID, key: str) -> User:
    return db.scalars(select(User).where(User.email == email_for(key, sandbox_id))).one()


def race_bots(db: Session, *, sandbox_id: uuid.UUID, count: int, now: datetime) -> list[User]:
    run = secrets.token_hex(4)
    bots = [
        User(
            full_name=f"Race bot {i + 1}",
            email=email_for(f"bot-{run}-{i + 1}", sandbox_id),
            password_hash=UNUSABLE_PASSWORD,
            role="patient",
            timezone="Europe/London",
            sandbox_id=sandbox_id,
            created_at=now,
        )
        for i in range(count)
    ]
    db.add_all(bots)
    db.flush()
    return bots
