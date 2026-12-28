"""Shared fixtures. Integration tests need TEST_DATABASE_URL (a disposable Postgres DB)."""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.clock import FixedClock
from app.core.config import Settings, _normalize_db_url
from app.db.engine import make_engine, make_sessionmaker

BACKEND = Path(__file__).resolve().parents[1]
MONDAY_8AM = datetime(2027, 1, 11, 8, 0, tzinfo=UTC)


def _test_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", "")
    if not url:
        if os.environ.get("SLOTZERO_REQUIRE_DB") == "1":
            pytest.fail("TEST_DATABASE_URL is required in this environment")
        pytest.skip("TEST_DATABASE_URL not set; start one with scripts/local_pg.sh start")
    return _normalize_db_url(url)


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(database_url=_test_url(), env="test")


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


@pytest.fixture(scope="session")
def engine(test_settings: Settings) -> Iterator[Engine]:
    eng = make_engine(test_settings)
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config(test_settings.database_url), "head")
    yield eng
    eng.dispose()


def truncate_all(eng: Engine) -> None:
    with eng.begin() as conn:
        tables = conn.execute(
            text(
                "SELECT tablename FROM pg_tables WHERE schemaname='public' "
                "AND tablename <> 'alembic_version'"
            )
        ).scalars()
        names = ", ".join(f'"{t}"' for t in tables)
        if names:
            conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def session_factory(engine: Engine) -> Iterator[sessionmaker[Session]]:
    yield make_sessionmaker(engine)
    truncate_all(engine)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    session = session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(MONDAY_8AM)
