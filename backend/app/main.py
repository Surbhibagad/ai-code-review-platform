"""FastAPI application factory and ASGI entrypoint."""

import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.health import router as health_router
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import _error_payload, register_exception_handlers
from app.core.logging import configure_logging, get_logger

# Allow small multipart/JSON envelope overhead above raw upload limit.
_HEADER_OVERHEAD_BYTES = 8192


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure a FastAPI application instance."""
    active_settings = settings or get_settings()
    configure_logging(active_settings.log_level)
    logger = get_logger(__name__)

    app = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description=(
            "Modular backend combining deterministic static analysis, complexity "
            "heuristics, optional local AI review via Ollama, and isolated test validation."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    max_request_bytes = active_settings.max_upload_size_bytes + _HEADER_OVERHEAD_BYTES

    @app.middleware("http")
    async def request_guard_and_logging(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_bytes = int(content_length)
            except ValueError:
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content=_error_payload(
                        "INVALID_CONTENT_LENGTH",
                        "Invalid Content-Length header.",
                    ),
                )
            if declared_bytes > max_request_bytes:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content=_error_payload(
                        "PAYLOAD_TOO_LARGE",
                        (
                            f"Request body ({declared_bytes} bytes) exceeds maximum "
                            f"allowed limit ({max_request_bytes} bytes)."
                        ),
                        [{"max_bytes": max_request_bytes}],
                    ),
                )

        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s -> %d (%.2f ms)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_v1_router, prefix=active_settings.api_v1_prefix)

    logger.info(
        "Initialized %s v%s in %s mode",
        active_settings.app_name,
        active_settings.app_version,
        active_settings.app_env,
    )
    return app


app = create_app()
