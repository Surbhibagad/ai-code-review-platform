"""Aggregate router for API v1 endpoints."""

from fastapi import APIRouter

from app.api.v1.ai import router as ai_router
from app.api.v1.auth import router as auth_router
from app.api.v1.code import router as code_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.debug import router as debug_router
from app.api.v1.reviews import router as reviews_router
from app.api.v1.tests_api import router as tests_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(code_router)
api_v1_router.include_router(debug_router)
api_v1_router.include_router(tests_router)
api_v1_router.include_router(reviews_router)
api_v1_router.include_router(dashboard_router)
