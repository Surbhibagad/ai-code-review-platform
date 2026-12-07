"""Pydantic schemas for persisted code reviews, history pagination, and dashboard metrics."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.ai import AIReviewFeedback
from app.schemas.analysis import (
    AnalysisFinding,
    ComplexitySummary,
    ToolExecutionStatus,
)
from app.schemas.common import SupportedLanguage


class CodeReviewRequest(BaseModel):
    """Request payload for `POST /api/v1/code/review`."""

    source_code: str = Field(..., min_length=1)
    language: SupportedLanguage = SupportedLanguage.PYTHON
    filename: str | None = Field(default=None, max_length=255)
    project_name: str | None = Field(default=None, max_length=100)
    include_ruff: bool = True
    include_semgrep: bool = True
    use_ai: bool = True

    @field_validator("source_code")
    @classmethod
    def ensure_non_blank_code(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("source_code must not be empty or whitespace only.")
        return value

    @field_validator("project_name")
    @classmethod
    def normalize_project_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ReviewSummaryItem(BaseModel):
    """Lightweight review summary used in paginated history and dashboard lists."""

    review_id: UUID
    submission_id: UUID
    filename: str
    language: str
    project_name: str | None = None
    status: str
    syntax_valid: bool
    ai_used: bool
    ai_model: str | None = None
    total_findings: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    info_count: int
    highest_severity: str
    created_at: datetime


class ReviewHistoryResponse(BaseModel):
    """Paginated response for `GET /api/v1/reviews`."""

    items: list[ReviewSummaryItem]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)


class GeneratedTestPreview(BaseModel):
    """Summary of generated tests attached to a review."""

    id: UUID
    test_code: str
    validation_status: str
    execution_report: dict[str, Any] | None = None
    created_at: datetime


class ReviewDetailResponse(BaseModel):
    """Full stored review detail returned by `POST /api/v1/code/review` and `GET /api/v1/reviews/{id}`."""

    review_id: UUID
    submission_id: UUID
    filename: str
    language: str
    project_name: str | None = None
    source_code: str
    code_hash: str
    line_count: int
    byte_size: int
    status: str
    syntax_valid: bool
    ai_used: bool
    ai_model: str | None = None
    ai_summary: str | None = None
    ai_feedback: AIReviewFeedback | None = None
    ai_notice: str | None = None
    total_findings: int
    severity_counts: dict[str, int]
    findings: list[AnalysisFinding]
    complexity: ComplexitySummary
    tools: list[ToolExecutionStatus]
    limitations: list[str]
    generated_tests: list[GeneratedTestPreview] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DeleteReviewResponse(BaseModel):
    """Confirmation returned after deleting a review."""

    deleted: bool = True
    review_id: UUID


class DailyReviewTrend(BaseModel):
    """Daily aggregated review and finding count for dashboard charts."""

    date: str
    review_count: int
    issue_count: int


class DashboardMetricsResponse(BaseModel):
    """Real aggregated metrics computed from persisted reviews and submissions."""

    total_reviews: int = Field(ge=0)
    total_submissions: int = Field(ge=0)
    total_issues: int = Field(ge=0)
    critical_findings: int = Field(ge=0)
    high_findings: int = Field(ge=0)
    medium_findings: int = Field(ge=0)
    low_findings: int = Field(ge=0)
    info_findings: int = Field(ge=0)
    language_breakdown: dict[str, int] = Field(default_factory=dict)
    recent_reviews: list[ReviewSummaryItem] = Field(default_factory=list)
    daily_trends: list[DailyReviewTrend] = Field(default_factory=list)
