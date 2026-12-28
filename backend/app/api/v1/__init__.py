from fastapi import APIRouter

from app.api.v1 import appointments, auth, doctor, doctors

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(doctors.router)
router.include_router(appointments.router)
router.include_router(doctor.router)
