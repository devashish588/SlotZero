import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> None:
    get_settings.cache_clear()


def test_postgres_scheme_gets_psycopg_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@host/db?sslmode=require")
    assert get_settings().database_url == "postgresql+psycopg://u:p@host/db?sslmode=require"


def test_postgresql_scheme_gets_psycopg_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u@host/db")
    assert get_settings().database_url == "postgresql+psycopg://u@host/db"


def test_env_defaults_to_prod_with_secure_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SLOTZERO_ENV", raising=False)
    settings = get_settings()
    assert settings.env == "prod"
    assert settings.cookie_secure is True


def test_dev_env_disables_secure_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SLOTZERO_ENV", "dev")
    assert get_settings().cookie_secure is False


def test_vercel_flag_means_serverless(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VERCEL", "1")
    assert get_settings().serverless is True
