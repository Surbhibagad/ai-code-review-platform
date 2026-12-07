"""FastAPI dependency providers for services, database sessions, and auth."""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.ai.base import AIProvider
from app.ai.ollama_provider import OllamaAIProvider
from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError
from app.database.session import get_db
from app.models.user import User
from app.services.ai_review_service import AIReviewService
from app.services.analysis_service import AnalysisService
from app.services.auth_service import AuthService
from app.services.debugging_service import DebuggingService
from app.services.review_service import ReviewService
from app.services.sandbox_runner import DockerSandboxRunner
from app.services.submission_service import SubmissionService
from app.services.test_generator_service import TestGeneratorService
from app.services.test_validation_service import TestValidationService

_bearer_scheme = HTTPBearer(auto_error=False)


def get_submission_service(
    settings: Settings = Depends(get_settings),
) -> SubmissionService:
    """Provide a SubmissionService instance bound to active application settings."""
    return SubmissionService(settings=settings)


def get_analysis_service(
    settings: Settings = Depends(get_settings),
) -> AnalysisService:
    """Provide an AnalysisService instance bound to active application settings."""
    return AnalysisService(settings=settings)


def get_auth_service(
    settings: Settings = Depends(get_settings),
) -> AuthService:
    """Provide an AuthService instance bound to active application settings."""
    return AuthService(settings=settings)


def get_ai_provider(
    settings: Settings = Depends(get_settings),
) -> AIProvider:
    """Provide the configured AIProvider implementation (Ollama locally)."""
    return OllamaAIProvider(settings=settings)


def get_ai_review_service(
    settings: Settings = Depends(get_settings),
    provider: AIProvider = Depends(get_ai_provider),
) -> AIReviewService:
    """Provide an AIReviewService wired with the active AIProvider."""
    return AIReviewService(settings=settings, provider=provider)


def get_review_service(
    settings: Settings = Depends(get_settings),
    analysis_service: AnalysisService = Depends(get_analysis_service),
    ai_review_service: AIReviewService = Depends(get_ai_review_service),
) -> ReviewService:
    """Provide a ReviewService instance bound to active settings, analyzers, and AI."""
    return ReviewService(
        settings=settings,
        analysis_service=analysis_service,
        ai_review_service=ai_review_service,
    )


def get_debugging_service(
    settings: Settings = Depends(get_settings),
    provider: AIProvider = Depends(get_ai_provider),
) -> DebuggingService:
    """Provide a DebuggingService bound to active settings and AIProvider."""
    return DebuggingService(settings=settings, provider=provider)


def get_test_generator_service(
    settings: Settings = Depends(get_settings),
    provider: AIProvider = Depends(get_ai_provider),
) -> TestGeneratorService:
    """Provide a TestGeneratorService bound to active settings and AIProvider."""
    return TestGeneratorService(settings=settings, provider=provider)


def get_sandbox_runner(
    settings: Settings = Depends(get_settings),
) -> DockerSandboxRunner:
    """Provide the DockerSandboxRunner configured from active settings."""
    return DockerSandboxRunner(settings=settings)


def get_test_validation_service(
    settings: Settings = Depends(get_settings),
    sandbox_runner: DockerSandboxRunner = Depends(get_sandbox_runner),
) -> TestValidationService:
    """Provide a TestValidationService wired with the Docker sandbox runner."""
    return TestValidationService(settings=settings, sandbox_runner=sandbox_runner)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    """Resolve authenticated user via JWT Bearer token or local workspace fallback."""
    if credentials is not None:
        return auth_service.resolve_user_from_token(db, credentials.credentials)

    if settings.auth_required:
        raise AuthenticationError("Bearer authentication token is required.")

    return auth_service.get_or_create_local_workspace_user(db)
