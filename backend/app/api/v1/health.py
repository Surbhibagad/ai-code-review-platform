"""Health check endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.health import HealthChecks, HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API service health",
)
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service health metadata and subsystem configuration state."""
    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
        checks=HealthChecks(
            api="ok",
            ai_mode="configured_unverified" if settings.ai_enabled else "disabled",
            sandbox_mode=(
                "configured_unverified" if settings.sandbox_enabled else "disabled"
            ),
        ),
    )
