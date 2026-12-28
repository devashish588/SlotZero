"""Runtime settings, read once from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

Env = Literal["dev", "test", "prod"]


@dataclass(frozen=True)
class Settings:
    database_url: str
    env: Env = "prod"
    serverless: bool = False
    anthropic_api_key: str | None = None
    session_days: int = 7
    assistant_daily_limit: int = 300

    @property
    def cookie_secure(self) -> bool:
        return self.env == "prod"


def _env_name(raw: str | None) -> Env:
    value = (raw or "prod").strip().lower()
    if value == "dev":
        return "dev"
    if value == "test":
        return "test"
    return "prod"


def _normalize_db_url(url: str) -> str:
    # Hosted providers hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        database_url=_normalize_db_url(os.environ.get("DATABASE_URL", "")),
        env=_env_name(os.environ.get("SLOTZERO_ENV")),
        serverless=os.environ.get("VERCEL") == "1",
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY") or None,
        assistant_daily_limit=int(os.environ.get("SLOTZERO_ASSISTANT_DAILY_LIMIT") or 300),
    )
