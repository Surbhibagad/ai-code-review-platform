"""Strict Pydantic schemas for validated AI code review output and provider health."""

from typing import Literal

from pydantic import BaseModel, Field


class AISuggestionItem(BaseModel):
    """Single AI-generated review finding or improvement suggestion."""

    title: str = Field(..., min_length=1, max_length=200)
    severity: Literal["high", "medium", "low", "info"] = "medium"
    category: Literal[
        "bug_risk",
        "logic",
        "security",
        "performance",
        "readability",
        "edge_case",
        "maintainability",
    ] = "readability"
    line_number: int | None = Field(default=None, ge=1)
    explanation: str = Field(..., min_length=1, max_length=2000)
    why_it_matters: str = Field(..., min_length=1, max_length=1000)
    suggested_fix: str | None = Field(default=None, max_length=4000)
    is_deterministic: bool = False
    verification_status: Literal["unverified_suggestion"] = "unverified_suggestion"


class AIReviewFeedback(BaseModel):
    """Validated structured JSON response returned by an AIProvider for code review."""

    summary: str = Field(..., min_length=1, max_length=2000)
    potential_bugs: list[AISuggestionItem] = Field(default_factory=list, max_length=15)
    improvements: list[AISuggestionItem] = Field(default_factory=list, max_length=15)
    edge_cases: list[str] = Field(default_factory=list, max_length=15)
    disclaimer: str = (
        "AI-generated feedback is probabilistic and unverified. "
        "Review suggestions carefully and validate with tests before applying changes."
    )


class AIStatusResponse(BaseModel):
    """Live diagnostic status of the configured local AI provider."""

    enabled: bool
    provider: str
    configured_model: str
    base_url: str
    reachable: bool
    model_available: bool
    available_models: list[str] = Field(default_factory=list)
    detail: str
