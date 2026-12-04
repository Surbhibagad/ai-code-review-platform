"""FastAPI dependency providers for services and configuration."""

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.submission_service import SubmissionService


def get_submission_service(
    settings: Settings = Depends(get_settings),
) -> SubmissionService:
    """Provide a SubmissionService instance bound to active application settings."""
    return SubmissionService(settings=settings)
