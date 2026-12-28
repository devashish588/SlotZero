from fastapi.testclient import TestClient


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
