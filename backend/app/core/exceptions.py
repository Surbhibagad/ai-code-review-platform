"""Custom application exceptions and centralized FastAPI error handlers."""

from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """Base domain exception mapped to a structured HTTP JSON response."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "APPLICATION_ERROR",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or []


class PayloadTooLargeError(AppError):
    """Raised when submitted code or uploaded file exceeds configured byte limits."""

    def __init__(self, message: str, *, max_bytes: int | None = None) -> None:
        details = [{"max_bytes": max_bytes}] if max_bytes is not None else []
        super().__init__(
            message=message,
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            error_code="PAYLOAD_TOO_LARGE",
            details=details,
        )


class UnsupportedLanguageError(AppError):
    """Raised when a recognized language does not yet have an active analyzer."""

    def __init__(self, language: str) -> None:
        super().__init__(
            message=(
                f"Language '{language}' is planned for future support. "
                "Currently only 'python' is supported."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="UNSUPPORTED_LANGUAGE",
            details=[{"language": language, "supported_languages": ["python"]}],
        )


class InvalidFileUploadError(AppError):
    """Raised when an uploaded file fails extension, encoding, or filename checks."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_FILE_UPLOAD",
        )


class AuthenticationError(AppError):
    """Raised when credentials or JWT bearer tokens fail verification."""

    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="AUTHENTICATION_FAILED",
        )


class ForbiddenError(AppError):
    """Raised when an authenticated user attempts to access another user's record."""

    def __init__(self, message: str = "You do not have permission to access this resource.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
        )


class ResourceNotFoundError(AppError):
    """Raised when a requested database entity does not exist."""

    def __init__(self, message: str = "Requested resource was not found.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="NOT_FOUND",
        )


class ConflictError(AppError):
    """Raised on uniqueness conflicts such as duplicate email registration."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="CONFLICT",
        )


class AIServiceUnavailableError(AppError):
    """Raised when the configured local AI provider is unreachable or disabled."""

    def __init__(self, message: str = "Local AI service is unavailable.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="AI_SERVICE_UNAVAILABLE",
        )


class AIResponseValidationError(AppError):
    """Raised when LLM output exceeds limits or fails strict JSON schema validation."""

    def __init__(self, message: str = "AI output failed structured validation.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            error_code="AI_RESPONSE_INVALID",
        )


def _error_payload(
    error_code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "error_code": error_code,
        "message": message,
        "details": details or [],
        "timestamp": datetime.now(UTC).isoformat(),
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized exception handlers to the FastAPI application."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "Handled application error on %s %s: %s (%s)",
            request.method,
            request.url.path,
            exc.error_code,
            exc.message,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.error_code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_errors = [
            {
                "field": ".".join(str(part) for part in err.get("loc", ())),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "validation_error"),
            }
            for err in exc.errors()
        ]
        logger.info(
            "Request validation failed on %s %s (%d errors)",
            request.method,
            request.url.path,
            len(sanitized_errors),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload(
                "VALIDATION_ERROR",
                "Request validation failed.",
                sanitized_errors,
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled server error on %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                "INTERNAL_SERVER_ERROR",
                "An unexpected internal error occurred.",
            ),
        )
