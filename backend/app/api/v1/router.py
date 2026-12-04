"""Aggregate router for API v1 endpoints."""

from fastapi import APIRouter

from app.api.v1.code import router as code_router

api_v1_router = APIRouter()
api_v1_router.include_router(code_router)
