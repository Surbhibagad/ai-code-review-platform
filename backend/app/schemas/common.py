"""Shared Pydantic schemas and enumerations across API endpoints."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SupportedLanguage(str, Enum):
    """Programming languages recognized by the platform."""

    PYTHON = "python"
    JAVA = "java"
    CPP = "cpp"


ACTIVE_LANGUAGES: frozenset[SupportedLanguage] = frozenset({SupportedLanguage.PYTHON})

LANGUAGE_EXTENSIONS: dict[SupportedLanguage, tuple[str, ...]] = {
    SupportedLanguage.PYTHON: (".py",),
    SupportedLanguage.JAVA: (".java",),
    SupportedLanguage.CPP: (".cpp", ".cc", ".cxx", ".hpp", ".h"),
}


class ErrorResponse(BaseModel):
    """Consistent error envelope returned by centralized exception handlers."""

    error_code: str
    message: str
    details: list[dict[str, Any]] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
