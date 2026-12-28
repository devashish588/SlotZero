from fastapi import APIRouter

from app.api.v1 import appointments, assistant, auth, demo, doctor, doctors, notifications, time

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(doctors.router)
router.include_router(appointments.router)
router.include_router(doctor.router)
router.include_router(notifications.router)
router.include_router(time.router)
router.include_router(demo.router)
router.include_router(assistant.router)
