"""Put the shared demo accounts back to their starting state. For the operator only.

Usage: uv run python -m scripts.reset_demo --yes

Deletes EVERY account outside a visitor's sandbox, registered ones included, with their
appointments. Then it seeds the demo people again. Sandboxes are left alone.
"""

from __future__ import annotations

import argparse
import os
import secrets
from datetime import datetime

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.clock import SystemClock
from app.core.config import get_settings
from app.db.engine import make_engine, make_sessionmaker, unit_of_work
from app.db.models import User
from scripts.seed import seed_global


def reset_global(db: Session, *, password: str, now: datetime) -> None:
    db.execute(delete(User).where(User.sandbox_id.is_(None)))  # the rest goes by cascade
    seed_global(db, password=password, now=now)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="really delete the shared data")
    if not parser.parse_args().yes:
        parser.error("this deletes every account outside the sandboxes; add --yes to go ahead")
    password = os.environ.get("SLOTZERO_SEED_PASSWORD") or secrets.token_urlsafe(12)
    with unit_of_work(make_sessionmaker(make_engine(get_settings()))) as db:
        reset_global(db, password=password, now=SystemClock().now())
    print("Shared demo data reset.")
    if not os.environ.get("SLOTZERO_SEED_PASSWORD"):
        print(f"Generated demo password (shown once): {password}")


if __name__ == "__main__":
    main()
