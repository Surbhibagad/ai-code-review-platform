"""Health check endpoint."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import check_database_connection, get_db
from app.schemas.health import HealthChecks, HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API and dependency health",
)
async def health_check(
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> HealthResponse:
    """Return service health metadata and database/AI/sandbox configuration state."""
    db_ok = check_database_connection(db)
    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
        checks=HealthChecks(
            api="ok",
            database="ok" if db_ok else "unavailable",
            ai_mode="configured_unverified" if settings.ai_enabled else "disabled",
            sandbox_mode=(
                "configured_unverified" if settings.sandbox_enabled else "disabled"
            ),
        ),
    )
