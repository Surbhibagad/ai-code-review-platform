"""Shared Pydantic schemas and enumerations across API endpoints."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class SupportedLanguage(StrEnum):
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
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
