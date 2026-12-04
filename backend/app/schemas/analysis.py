"""Pydantic schemas for static analysis, security findings, and complexity estimates."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import SupportedLanguage


class SeverityLevel(StrEnum):
    """Normalized severity levels across all static and security analyzers."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class FindingCategory(StrEnum):
    """Normalized categories of static analysis findings."""

    SYNTAX = "syntax"
    BUG_RISK = "bug_risk"
    UNUSED_CODE = "unused_code"
    CODE_QUALITY = "code_quality"
    SECURITY = "security"
    COMPLEXITY = "complexity"
    PERFORMANCE = "performance"
    DUPLICATION = "duplication"


class AnalysisFinding(BaseModel):
    """Single structured static analysis finding."""

    source_tool: str
    category: FindingCategory
    severity: SeverityLevel
    line_number: int | None = Field(default=None, ge=1)
    column_number: int | None = Field(default=None, ge=1)
    end_line_number: int | None = Field(default=None, ge=1)
    rule_id: str | None = None
    message: str
    suggestion: str | None = None
    is_deterministic: bool = True


class FunctionComplexity(BaseModel):
    """Cyclomatic and heuristic Big-O complexity metrics for a single function."""

    name: str
    line_number: int = Field(ge=1)
    end_line_number: int = Field(ge=1)
    cyclomatic_complexity: int = Field(ge=1)
    complexity_rank: str
    max_loop_depth: int = Field(ge=0)
    has_recursion: bool
    recursive_call_count: int = Field(ge=0)
    estimated_time_complexity: str
    estimated_space_complexity: str
    is_heuristic: bool = True
    assumptions: list[str] = Field(default_factory=list)
    inefficient_patterns: list[str] = Field(default_factory=list)


class ComplexitySummary(BaseModel):
    """File-level complexity summary and per-function heuristics."""

    total_functions: int = Field(ge=0)
    max_cyclomatic_complexity: int = Field(ge=0)
    average_cyclomatic_complexity: float = Field(ge=0.0)
    maintainability_index: float | None = None
    functions: list[FunctionComplexity] = Field(default_factory=list)
    disclaimer: str = (
        "Big-O time and space estimates are static AST heuristics based on loop nesting "
        "and recursion shape; exact asymptotic complexity cannot be proven for arbitrary code."
    )


class ToolExecutionStatus(BaseModel):
    """Execution status of an individual analyzer tool."""

    tool_name: str
    available: bool
    executed: bool
    findings_count: int = Field(ge=0)
    note: str | None = None


class CodeAnalyzeRequest(BaseModel):
    """Request payload for `POST /api/v1/code/analyze`."""

    source_code: str = Field(..., min_length=1)
    language: SupportedLanguage = SupportedLanguage.PYTHON
    filename: str | None = Field(default=None, max_length=255)
    include_ruff: bool = True
    include_semgrep: bool = True

    @field_validator("source_code")
    @classmethod
    def ensure_non_blank_code(cls, value: str) -> str:
        """Reject whitespace-only code while preserving indentation."""
        if not value.strip():
            raise ValueError("source_code must not be empty or whitespace only.")
        return value


class CodeAnalysisResponse(BaseModel):
    """Structured output returned by deterministic static & complexity analysis."""

    analysis_id: UUID
    language: SupportedLanguage
    filename: str
    syntax_valid: bool
    code_hash: str
    line_count: int = Field(ge=1)
    total_findings: int = Field(ge=0)
    severity_counts: dict[str, int]
    findings: list[AnalysisFinding]
    complexity: ComplexitySummary
    tools: list[ToolExecutionStatus]
    limitations: list[str]
    analyzed_at: datetime
