from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.clock import FixedClock
from tests.conftest import signup


def test_register_signs_in_as_patient(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Asha Verma",
            "email": "asha@test.dev",
            "password": "password-123",
            "timezone": "Asia/Kolkata",
            "role": "doctor",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["user"]["role"] == "patient"
    assert body["user"]["is_demo"] is False
    assert body["csrf_token"]
    assert "slotzero_session" in response.cookies
    assert client.get("/api/v1/auth/me").json()["user"]["email"] == "asha@test.dev"


def test_register_rejects_disallowed_zone(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Asha",
            "email": "a@test.dev",
            "password": "password-123",
            "timezone": "UTC",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "Asia/Kolkata" in response.json()["error"]["message"]


def test_register_short_password_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Asha",
            "email": "a@test.dev",
            "password": "short",
            "timezone": "Asia/Kolkata",
        },
    )
    assert response.status_code == 422
    assert "password" in response.json()["error"]["message"]


def test_register_duplicate_email_any_case(client: TestClient) -> None:
    signup(client)
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Other",
            "email": " ASHA@test.dev ",
            "password": "password-123",
            "timezone": "Asia/Kolkata",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_TAKEN"


def test_login_wrong_password(client: TestClient) -> None:
    signup(client)
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"email": "asha@test.dev", "password": "wrong-password"}
    )
    assert response.status_code == 401
    assert response.json()["error"] == {
        "code": "INVALID_CREDENTIALS",
        "message": "Email or password is incorrect.",
    }


def test_login_email_case_and_spaces(client: TestClient) -> None:
    signup(client)
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"email": " ASHA@test.dev ", "password": "password-123"}
    )
    assert response.status_code == 200
    assert response.json()["user"]["timezone"] == "Asia/Kolkata"


def test_me_without_cookie_is_401(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_me_after_logout_is_401(client: TestClient) -> None:
    csrf = signup(client)
    old_cookie = client.cookies.get("slotzero_session")
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.set("slotzero_session", old_cookie or "")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_logout_requires_csrf(client: TestClient) -> None:
    signup(client)
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_INVALID"


def test_patch_me_requires_csrf(client: TestClient) -> None:
    signup(client)
    response = client.patch("/api/v1/me", json={"timezone": "Europe/London"})
    assert response.status_code == 403


def test_patch_me_changes_zone(client: TestClient) -> None:
    csrf = signup(client)
    response = client.patch(
        "/api/v1/me", json={"timezone": "Europe/London"}, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 200
    assert response.json()["user"]["timezone"] == "Europe/London"


def test_patch_me_rejects_alias_zone(client: TestClient) -> None:
    csrf = signup(client)
    response = client.patch(
        "/api/v1/me", json={"timezone": "Asia/Calcutta"}, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 422


def test_login_rate_limited_after_10_attempts(client: TestClient) -> None:
    for _ in range(10):
        client.post("/api/v1/auth/login", json={"email": "x@test.dev", "password": "wrong-pass"})
    response = client.post(
        "/api/v1/auth/login", json={"email": "x@test.dev", "password": "wrong-pass"}
    )
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"


def test_expired_session_is_401(client: TestClient, clock: FixedClock) -> None:
    signup(client)
    clock.advance(timedelta(days=8))
    assert client.get("/api/v1/auth/me").status_code == 401


def test_successful_logins_do_not_lock_the_account(client: TestClient) -> None:
    signup(client)
    for _ in range(12):
        client.cookies.clear()
        ok = client.post(
            "/api/v1/auth/login", json={"email": "asha@test.dev", "password": "password-123"}
        )
        assert ok.status_code == 200
    wrong = client.post(
        "/api/v1/auth/login", json={"email": "asha@test.dev", "password": "wrong-password"}
    )
    assert wrong.status_code == 401


def test_ten_failures_lock_that_account_for_this_ip(client: TestClient) -> None:
    signup(client)
    client.cookies.clear()
    for _ in range(10):
        client.post(
            "/api/v1/auth/login", json={"email": "asha@test.dev", "password": "wrong-pass1"}
        )
    locked = client.post(
        "/api/v1/auth/login", json={"email": "asha@test.dev", "password": "password-123"}
    )
    assert locked.status_code == 429
