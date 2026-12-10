from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.links import router as links_router
from app.api.v1.notes import router as notes_router
from app.api.v1.recommendations import router as recommendations_router
from app.api.v1.telemetry import router as telemetry_router
from app.api.v1.tests import router as tests_router
from app.api.v1.users import router as users_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(links_router)
api_v1_router.include_router(notes_router)
api_v1_router.include_router(recommendations_router)
api_v1_router.include_router(tests_router)
api_v1_router.include_router(telemetry_router)