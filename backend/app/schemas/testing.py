"""Pydantic schemas for unit test generation and isolated test validation."""

from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import SupportedLanguage


class TestCaseCategory(StrEnum):
    """Categorization of generated unit test scenarios."""

    NORMAL = "normal"
    BOUNDARY = "boundary"
    INVALID_INPUT = "invalid_input"


class TestCaseSuggestion(BaseModel):
    """Structured test case suggestion presented before execution."""

    name: str = Field(..., min_length=1, max_length=150)
    category: TestCaseCategory
    target_function: str = Field(..., min_length=1, max_length=150)
    description: str = Field(..., min_length=1, max_length=1000)
    sample_input: str = Field(..., min_length=1, max_length=500)
    expected_behavior: str = Field(..., min_length=1, max_length=500)
    is_deterministic: bool = True


class TestGenerateRequest(BaseModel):
    """Request payload for `POST /api/v1/tests/generate`."""

    source_code: str = Field(..., min_length=1)
    language: SupportedLanguage = SupportedLanguage.PYTHON
    filename: str | None = Field(default=None, max_length=255)
    submission_id: UUID | None = None
    review_id: UUID | None = None
    use_ai: bool = True

    @field_validator("source_code")
    @classmethod
    def ensure_non_blank_code(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("source_code must not be empty or whitespace only.")
        return value


class GeneratedTestsAIItem(BaseModel):
    """AI-proposed test case suggestion validated via Pydantic."""

    name: str = Field(..., min_length=1, max_length=150)
    category: TestCaseCategory
    target_function: str = Field(..., min_length=1, max_length=150)
    description: str = Field(..., min_length=1, max_length=1000)
    sample_input: str = Field(..., min_length=1, max_length=500)
    expected_behavior: str = Field(..., min_length=1, max_length=500)


class GeneratedTestsAIOutput(BaseModel):
    """Strict JSON schema expected from AIProvider for test generation."""

    suggested_cases: list[GeneratedTestsAIItem] = Field(default_factory=list, max_length=25)
    pytest_code: str = Field(..., min_length=1, max_length=30_000)


class TestGenerateResponse(BaseModel):
    """Generated Pytest test suggestions and code returned before validation/execution."""

    generated_test_id: UUID
    submission_id: UUID
    language: SupportedLanguage
    filename: str
    detected_functions: list[str]
    suggested_cases: list[TestCaseSuggestion]
    pytest_code: str
    syntax_valid: bool
    ai_used: bool
    ai_model: str | None = None
    ai_notice: str | None = None
    validation_status: str
    created_at: datetime


class TestValidateRequest(BaseModel):
    """Request payload for `POST /api/v1/tests/validate`."""

    source_code: str = Field(..., min_length=1)
    test_code: str = Field(..., min_length=1)
    language: SupportedLanguage = SupportedLanguage.PYTHON
    filename: str | None = Field(default=None, max_length=255)
    generated_test_id: UUID | None = None
    run_in_sandbox: bool = True

    @field_validator("source_code", "test_code")
    @classmethod
    def ensure_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Code fields must not be empty or whitespace only.")
        return value


class SandboxExecutionReport(BaseModel):
    """Execution outcome and enforced container security controls."""

    sandbox_enabled: bool
    docker_available: bool
    executed: bool
    timed_out: bool = False
    exit_code: int | None = None
    passed_count: int = Field(default=0, ge=0)
    failed_count: int = Field(default=0, ge=0)
    error_count: int = Field(default=0, ge=0)
    stdout: str | None = None
    stderr: str | None = None
    security_controls: list[str] = Field(default_factory=list)
    notice: str | None = None


class TestValidateResponse(BaseModel):
    """Result of syntax, structure, and isolated sandbox validation of Pytest code."""

    generated_test_id: UUID | None = None
    source_syntax_valid: bool
    test_syntax_valid: bool
    test_structure_valid: bool
    discovered_test_functions: list[str] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    validation_status: Literal[
        "passed",
        "failed",
        "timeout",
        "syntax_valid",
        "syntax_error",
        "invalid_structure",
    ]
    execution_report: SandboxExecutionReport
    validated_at: datetime
