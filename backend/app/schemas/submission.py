"""Pydantic request and response schemas for code submission."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import SupportedLanguage


class CodeSubmitRequest(BaseModel):
    """JSON payload for submitting source code for validation and review."""

    source_code: str = Field(
        ...,
        min_length=1,
        description="Raw source code text to validate and prepare for analysis.",
    )
    language: SupportedLanguage = Field(
        default=SupportedLanguage.PYTHON,
        description="Programming language of the submitted code.",
    )
    filename: str | None = Field(
        default=None,
        max_length=255,
        description="Optional original filename (sanitized before use).",
    )
    project_name: str | None = Field(
        default=None,
        max_length=100,
        description="Optional logical project label for grouping submissions.",
    )

    @field_validator("source_code")
    @classmethod
    def ensure_non_blank_code(cls, value: str) -> str:
        """Reject whitespace-only code while preserving original indentation."""
        if not value.strip():
            raise ValueError("source_code must not be empty or whitespace only.")
        return value

    @field_validator("project_name")
    @classmethod
    def normalize_project_name(cls, value: str | None) -> str | None:
        """Trim project_name and convert blank strings to None."""
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class CodeSubmissionResponse(BaseModel):
    """Structured metadata returned after validating a code submission."""

    submission_id: UUID
    language: SupportedLanguage
    filename: str
    project_name: str | None = None
    line_count: int = Field(ge=1)
    byte_size: int = Field(ge=1)
    code_hash: str
    status: Literal["validated"]
    persisted: bool = False
    accepted_at: datetime
    message: str
