"""Role and CSRF dependencies, exercised through a tiny test-only router."""

from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

from app.api.deps import DoctorUser, PatientWriter
from app.core.clock import FixedClock
from app.core.config import Settings
from app.main import create_app
from tests.conftest import signup


def _app(settings: Settings, clock: FixedClock) -> FastAPI:
    app = create_app(settings=settings, clock=clock)
    probe = APIRouter(prefix="/api/v1/probe")

    @probe.get("/doctor-only")
    def doctor_only(user: DoctorUser) -> dict[str, int]:
        return {"id": user.id}

    @probe.post("/patient-write")
    def patient_write(user: PatientWriter) -> dict[str, int]:
        return {"id": user.id}

    app.include_router(probe)
    return app


def test_patient_cannot_use_doctor_endpoint(
    test_settings: Settings, clock: FixedClock, session_factory: object
) -> None:
    with TestClient(_app(test_settings, clock)) as client:
        signup(client)
        response = client.get("/api/v1/probe/doctor-only")
        assert response.status_code == 403
        assert response.json()["error"] == {
            "code": "FORBIDDEN",
            "message": "This is only available to doctors.",
        }


def test_patient_write_needs_csrf_then_succeeds(
    test_settings: Settings, clock: FixedClock, session_factory: object
) -> None:
    with TestClient(_app(test_settings, clock)) as client:
        csrf = signup(client)
        assert client.post("/api/v1/probe/patient-write").status_code == 403
        wrong = client.post("/api/v1/probe/patient-write", headers={"X-CSRF-Token": "nope"})
        assert wrong.status_code == 403
        ok = client.post("/api/v1/probe/patient-write", headers={"X-CSRF-Token": csrf})
        assert ok.status_code == 200
