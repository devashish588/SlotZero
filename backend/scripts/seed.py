"""Create the global demo personas once. Usage: uv run python -m scripts.seed

Reads SLOTZERO_SEED_PASSWORD; if unset, generates one and prints it once.
"""

from __future__ import annotations

import os
import secrets
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.engine import make_engine, make_sessionmaker, unit_of_work
from app.db.models import Doctor, User
from app.db.queries import weekly_hour_rows
from app.demo.personas import PERSONAS

DOMAIN = "slotzero.demo"


def seed_global(db: Session, *, password: str, now: datetime) -> int:
    """Create any missing global personas. Returns how many were created."""
    created = 0
    password_hash = hash_password(password)
    for spec in PERSONAS:
        email = f"{spec.key}@{DOMAIN}"
        if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
            continue
        user = User(
            full_name=spec.full_name,
            email=email,
            password_hash=password_hash,
            role=spec.role,
            timezone=spec.timezone,
            created_at=now,
        )
        db.add(user)
        db.flush()
        if spec.role == "doctor":
            db.add(
                Doctor(
                    user_id=user.id,
                    specialization=spec.specialization or "General Practice",
                    bio=spec.bio,
                    consultation_minutes=spec.minutes,
                )
            )
            db.flush()
            db.add_all(weekly_hour_rows(user.id, spec.hours or {}))
        created += 1
    db.flush()
    return created


def main() -> None:
    password = os.environ.get("SLOTZERO_SEED_PASSWORD") or secrets.token_urlsafe(12)
    factory = make_sessionmaker(make_engine(get_settings()))
    with unit_of_work(factory) as db:
        created = seed_global(db, password=password, now=SystemClock().now())
    print(f"Seeded {created} demo account(s).")
    if created and not os.environ.get("SLOTZERO_SEED_PASSWORD"):
        print(f"Generated demo password (shown once): {password}")


if __name__ == "__main__":
    main()
