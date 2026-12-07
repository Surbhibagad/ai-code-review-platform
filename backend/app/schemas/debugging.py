"""Pydantic schemas for the debugging assistant and stack trace analyzer."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import SupportedLanguage


class StackFrame(BaseModel):
    """Single parsed frame extracted from a Python traceback."""

    filename: str
    line_number: int = Field(ge=1)
    function_name: str
    code_line: str | None = None


class DebugExplainRequest(BaseModel):
    """Request payload for `POST /api/v1/debug/explain`."""

    error_message: str = Field(..., min_length=1, max_length=10_000)
    stack_trace: str | None = Field(default=None, max_length=30_000)
    language: SupportedLanguage = SupportedLanguage.PYTHON
    source_code: str | None = Field(default=None)
    use_ai: bool = True
    submission_id: UUID | None = None

    @field_validator("error_message")
    @classmethod
    def ensure_non_blank_error(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("error_message must not be blank.")
        return cleaned


class DebugAIOutput(BaseModel):
    """Strict JSON schema expected from AIProvider for debugging assistance."""

    explanation: str = Field(..., min_length=1, max_length=3000)
    likely_root_cause: str = Field(..., min_length=1, max_length=2000)
    origin_hint: str | None = Field(default=None, max_length=1000)
    suggested_fixes: list[str] = Field(default_factory=list, max_length=10)
    corrected_code: str | None = Field(default=None, max_length=15_000)
    change_explanation: str | None = Field(default=None, max_length=2000)


class DebugExplainResponse(BaseModel):
    """Structured debugging explanation returned by `POST /api/v1/debug/explain`."""

    session_id: UUID
    language: SupportedLanguage
    error_type: str
    error_message: str
    frames: list[StackFrame] = Field(default_factory=list)
    origin_line: int | None = None
    origin_context: str | None = None
    explanation: str
    likely_root_cause: str
    suggested_fixes: list[str] = Field(default_factory=list)
    corrected_code: str | None = None
    change_explanation: str | None = None
    ai_used: bool
    ai_model: str | None = None
    ai_notice: str | None = None
    is_deterministic: bool
    disclaimer: str = (
        "Root cause hypotheses and suggested fixes must be reviewed and verified "
        "with tests before applying to production code."
    )
    created_at: datetime
