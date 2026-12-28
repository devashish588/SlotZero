"""Provision a doctor account from the server terminal (there is no public doctor signup).

Usage:
  uv run python -m scripts.create_doctor --name "Dr. Jane Doe" --email jane@example.test \
      --specialization Dermatology --timezone Asia/Kolkata [--minutes 30]
The password is read with getpass so it never lands in shell history.
"""

from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import func, select

from app.core.clock import SystemClock
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.engine import make_engine, make_sessionmaker, unit_of_work
from app.db.models import Doctor, User
from app.domain.scheduling import DURATIONS
from app.domain.zones import ALLOWED_ZONES


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--specialization", required=True)
    parser.add_argument("--timezone", required=True, choices=ALLOWED_ZONES)
    parser.add_argument("--minutes", type=int, default=30, choices=DURATIONS)
    args = parser.parse_args(argv)
    password = getpass.getpass("Password (10+ characters): ")
    if len(password) < 10:
        print("Password must be at least 10 characters.", file=sys.stderr)
        return 1
    email = args.email.strip().lower()
    factory = make_sessionmaker(make_engine(get_settings()))
    with unit_of_work(factory) as db:
        if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
            print("An account with that email already exists.", file=sys.stderr)
            return 1
        user = User(
            full_name=args.name.strip(),
            email=email,
            password_hash=hash_password(password),
            role="doctor",
            timezone=args.timezone,
            created_at=SystemClock().now(),
        )
        db.add(user)
        db.flush()
        db.add(
            Doctor(
                user_id=user.id,
                specialization=args.specialization.strip(),
                consultation_minutes=args.minutes,
            )
        )
    print(f"Created doctor {email}. They set their weekly hours after signing in.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
