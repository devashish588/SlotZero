"""Bring the database up to date. Vercel runs this in every build (see pyproject.toml).

Usage: uv run python -m scripts.migrate
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

from app.core.config import get_settings


def main() -> None:
    if not get_settings().database_url:
        # Fail the build: deploying without a database would only fail later, for visitors.
        raise SystemExit("DATABASE_URL is not set, so the database can't be brought up to date.")
    command.upgrade(Config(str(Path(__file__).parents[1] / "alembic.ini")), "head")
    print("Database is up to date.")


if __name__ == "__main__":
    main()
