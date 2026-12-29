"""scripts/migrate.py runs in every Vercel build, sometimes in two builds at once."""

import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, make_url, text

from app.core.config import Settings

BACKEND = Path(__file__).parents[2]


def start(database_url: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-m", "scripts.migrate"],
        cwd=BACKEND,
        env={**os.environ, "DATABASE_URL": database_url},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


@pytest.fixture
def empty_database(test_settings: Settings) -> Iterator[str]:
    url = make_url(test_settings.database_url)
    name = f"{url.database}_migrate"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as db:
        db.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
        db.execute(text(f'CREATE DATABASE "{name}"'))
    yield url.set(database=name).render_as_string(hide_password=False)
    with admin.connect() as db:
        db.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    admin.dispose()


def test_builds_at_the_same_time_leave_one_good_schema(empty_database: str) -> None:
    builds = [start(empty_database) for _ in range(4)]
    output = [b.communicate(timeout=60)[0] for b in builds]
    assert [b.returncode for b in builds] == [0] * 4, output
    engine = create_engine(empty_database)
    with engine.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM alembic_version")) == 1
        assert db.scalar(text("SELECT to_regclass('appointments')")) is not None
    engine.dispose()


def test_a_build_without_a_database_fails_and_says_why() -> None:
    build = start("")
    output = build.communicate(timeout=60)[0]
    assert build.returncode != 0
    assert "DATABASE_URL is not set" in output and "Traceback" not in output
