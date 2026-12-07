"""Tests for middleware guards, CORS, and centralized exception handling."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_invalid_content_length_header_returns_400(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/submit",
        content=b"{}",
        headers={"Content-Type": "application/json", "Content-Length": "not-a-number"},
    )

    assert response.status_code == 400
    assert response.json()["error_code"] == "INVALID_CONTENT_LENGTH"


def test_excessive_content_length_rejected_by_middleware(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/submit",
        content=b"{}",
        headers={"Content-Type": "application/json", "Content-Length": "9999999"},
    )

    assert response.status_code == 413
    assert response.json()["error_code"] == "PAYLOAD_TOO_LARGE"


def test_unhandled_exception_returns_safe_500_without_leaking_details(
    test_settings: Settings,
) -> None:
    app = create_app(settings=test_settings)

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret-db-password-must-not-leak")

    with TestClient(app, raise_server_exceptions=False) as tc:
        response = tc.get("/boom")

    assert response.status_code == 500
    body = response.json()
    assert body["error_code"] == "INTERNAL_SERVER_ERROR"
    assert "secret-db-password-must-not-leak" not in response.text


def test_cors_allows_configured_frontend_origin(client: TestClient) -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_rate_limiter_returns_429_when_limit_exceeded(test_settings: Settings) -> None:
    limited = test_settings.model_copy(
        update={"rate_limit_enabled": True, "rate_limit_requests_per_minute": 2}
    )
    app = create_app(settings=limited)
    with TestClient(app, raise_server_exceptions=False) as tc:
        assert tc.get("/openapi.json").status_code == 200
        assert tc.get("/openapi.json").status_code == 200
        blocked = tc.get("/openapi.json")
        assert blocked.status_code == 429
        assert blocked.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
        assert "retry-after" in {k.lower() for k in blocked.headers}
