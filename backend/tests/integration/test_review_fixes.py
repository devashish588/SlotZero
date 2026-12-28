import pytest
from fastapi.testclient import TestClient

from tests.conftest import signup

NUL = "a\u0000b"


@pytest.mark.parametrize(
    "path,body",
    [
        ("/api/v1/auth/login", {"email": NUL + "@x.dev", "password": "password-123"}),
        ("/api/v1/auth/login", {"email": "a@x.dev", "password": NUL}),
        (
            "/api/v1/auth/register",
            {
                "full_name": NUL,
                "email": "a@x.dev",
                "password": "password-123",
                "timezone": "Asia/Kolkata",
            },
        ),
        ("/api/v1/auth/login", {"email": "\ud800@x.dev", "password": "password-123"}),
    ],
)
def test_unstorable_text_is_422_not_500(
    client: TestClient, path: str, body: dict[str, str]
) -> None:
    import json

    response = client.post(
        path, content=json.dumps(body).encode(), headers={"content-type": "application/json"}
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_nul_in_search_query_is_422(client: TestClient) -> None:
    signup(client)
    response = client.get("/api/v1/doctors", params={"name": NUL})
    assert response.status_code == 422


def test_openapi_documents_the_real_error_body(client: TestClient) -> None:
    schema = client.get("/api/openapi.json").json()
    responses = schema["paths"]["/api/v1/auth/login"]["post"]["responses"]
    for status in ("401", "422", "429"):
        ref = responses[status]["content"]["application/json"]["schema"]["$ref"]
        assert ref.endswith("/ErrorBody"), status
    assert "HTTPValidationError" not in schema["components"]["schemas"]
