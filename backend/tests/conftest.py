"""Shared Pytest fixtures for Phase 1 backend tests."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings with tight size limits for boundary testing."""
    return Settings(
        app_env="testing",
        debug=False,
        log_level="WARNING",
        max_code_size_bytes=1024,
        max_upload_size_bytes=2048,
        ai_enabled=False,
        sandbox_enabled=False,
    )


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    """Provide a FastAPI TestClient wired with isolated test settings."""
    application = create_app(settings=test_settings)
    application.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client
