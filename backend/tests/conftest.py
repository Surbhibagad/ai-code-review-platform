"""Shared Pytest fixtures for backend unit and integration tests."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 - ensure all ORM models register on Base.metadata
from app.core.config import Settings, get_settings
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings with tight size limits for boundary testing."""
    return Settings(
        app_env="testing",
        debug=False,
        log_level="WARNING",
        database_url="sqlite+pysqlite:///:memory:",
        max_code_size_bytes=1024,
        max_upload_size_bytes=2048,
        ai_enabled=False,
        sandbox_enabled=False,
        auth_required=False,
        rate_limit_enabled=False,
        jwt_secret_key="pytest-only-secret-key-minimum-32-bytes",
    )


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide a fresh isolated in-memory SQLite session per test."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(test_settings: Settings, db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired with isolated settings and DB session."""
    application = create_app(settings=test_settings)
    application.dependency_overrides[get_settings] = lambda: test_settings

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    application.dependency_overrides[get_db] = _override_get_db
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client
