from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.main import create_app


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_security_headers(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["cache-control"] == "no-store"


def test_malformed_json_is_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        content=b"{not json",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["message"] == "The request body isn't valid JSON."


def test_missing_field_names_the_field(client: TestClient) -> None:
    response = client.post("/api/v1/auth/login", json={"email": "a@test.dev"})
    assert response.status_code == 422
    assert response.json()["error"]["message"].startswith("password:")


def test_wrong_type_is_422(client: TestClient) -> None:
    response = client.post("/api/v1/auth/login", json={"email": 5, "password": ["x"]})
    assert response.status_code == 422


def test_unknown_api_route_is_json_404(client: TestClient) -> None:
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_openapi_served_under_api(client: TestClient) -> None:
    assert client.get("/api/openapi.json").status_code == 200


def test_a_crash_keeps_the_security_headers(test_settings: Settings) -> None:
    app = create_app(settings=replace(test_settings, env="prod"))

    @app.get("/api/v1/crash")
    def crash() -> None:
        raise RuntimeError("secret detail")

    response = TestClient(app, raise_server_exceptions=False).get("/api/v1/crash")
    assert response.status_code == 500 and "secret" not in response.text
    for header in ("content-security-policy", "x-content-type-options"):
        assert header in response.headers
    assert "strict-transport-security" in response.headers
    assert response.headers["cache-control"] == "no-store"


def test_health_says_503_when_the_database_is_not_configured(test_settings: Settings) -> None:
    app = create_app(settings=replace(test_settings, database_url=""))
    response = TestClient(app, raise_server_exceptions=False).get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "error"}


def test_a_database_outage_reaches_the_server_log(test_settings: Settings) -> None:
    """The server logs what is re-raised; swallowing it would hide an outage."""
    url = "postgresql+psycopg://postgres@localhost:1/none"
    app = create_app(settings=replace(test_settings, database_url=url))
    body = {"email": "a@test.dev", "password": "password-1"}
    quiet = TestClient(app, raise_server_exceptions=False)
    assert quiet.post("/api/v1/auth/login", json=body).status_code == 500
    with pytest.raises(OperationalError):
        TestClient(app).post("/api/v1/auth/login", json=body)
