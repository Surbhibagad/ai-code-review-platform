"""Application service orchestrating static analysis and complexity evaluation."""

from datetime import UTC, datetime
from uuid import uuid4

from app.analyzers.registry import (
    PythonAnalyzerBundle,
    ensure_language_supported,
    get_python_analyzer_bundle,
)
from app.core.config import Settings
from app.core.exceptions import InvalidFileUploadError, PayloadTooLargeError
from app.schemas.analysis import (
    AnalysisFinding,
    CodeAnalysisResponse,
    CodeAnalyzeRequest,
    SeverityLevel,
    ToolExecutionStatus,
)
from app.schemas.common import LANGUAGE_EXTENSIONS, SupportedLanguage
from app.utils.validators import compute_sha256, count_lines, sanitize_filename

_SEVERITY_ORDER: dict[SeverityLevel, int] = {
    SeverityLevel.CRITICAL: 0,
    SeverityLevel.HIGH: 1,
    SeverityLevel.MEDIUM: 2,
    SeverityLevel.LOW: 3,
    SeverityLevel.INFO: 4,
}

_STATIC_LIMITATIONS: list[str] = [
    "Static analysis detects syntactic, stylistic, and known rule-based anti-patterns; it cannot detect every logical bug or verify runtime business correctness.",
    "Big-O time and space estimates are static AST heuristics and assume linear loop bounds unless proven otherwise.",
]


class AnalysisService:
    """Coordinates deterministic analyzers and aggregates structured findings."""

    def __init__(
        self,
        settings: Settings,
        bundle: PythonAnalyzerBundle | None = None,
    ) -> None:
        self._settings = settings
        self._bundle = bundle or get_python_analyzer_bundle()

    def analyze_code(self, payload: CodeAnalyzeRequest) -> CodeAnalysisResponse:
        """Run deterministic static and complexity analysis on submitted source code."""
        ensure_language_supported(payload.language)

        encoded = payload.source_code.encode("utf-8")
        if len(encoded) > self._settings.max_code_size_bytes:
            raise PayloadTooLargeError(
                (
                    f"Source code size ({len(encoded)} bytes) exceeds maximum allowed "
                    f"{self._settings.max_code_size_bytes} bytes."
                ),
                max_bytes=self._settings.max_code_size_bytes,
            )

        filename = sanitize_filename(payload.filename)
        if filename is None:
            filename = f"snippet{LANGUAGE_EXTENSIONS[SupportedLanguage.PYTHON][0]}"
        elif not filename.lower().endswith(".py"):
            raise InvalidFileUploadError(
                "Python analysis requires a '.py' filename extension."
            )

        ast_out = self._bundle.ast_analyzer.analyze(payload.source_code, filename)
        complexity_out = self._bundle.complexity_analyzer.analyze(payload.source_code)

        all_findings: list[AnalysisFinding] = list(ast_out.findings) + list(
            complexity_out.findings
        )
        tool_statuses: list[ToolExecutionStatus] = [
            ast_out.tool_status,
            complexity_out.tool_status,
        ]

        if payload.include_ruff:
            ruff_out = self._bundle.ruff_analyzer.analyze(payload.source_code, filename)
            all_findings.extend(ruff_out.findings)
            tool_statuses.append(ruff_out.tool_status)

        if payload.include_semgrep:
            if ast_out.syntax_valid:
                semgrep_out = self._bundle.semgrep_analyzer.analyze(
                    payload.source_code, filename
                )
                all_findings.extend(semgrep_out.findings)
                tool_statuses.append(semgrep_out.tool_status)
            else:
                tool_statuses.append(
                    ToolExecutionStatus(
                        tool_name="semgrep",
                        available=False,
                        executed=False,
                        findings_count=0,
                        note="Skipped Semgrep due to Python syntax error.",
                    )
                )

        sorted_findings = sorted(
            all_findings,
            key=lambda f: (
                _SEVERITY_ORDER[f.severity],
                f.line_number or 0,
                f.source_tool,
            ),
        )

        severity_counts = {level.value: 0 for level in SeverityLevel}
        for finding in sorted_findings:
            severity_counts[finding.severity.value] += 1

        return CodeAnalysisResponse(
            analysis_id=uuid4(),
            language=payload.language,
            filename=filename,
            syntax_valid=ast_out.syntax_valid,
            code_hash=compute_sha256(payload.source_code),
            line_count=count_lines(payload.source_code),
            total_findings=len(sorted_findings),
            severity_counts=severity_counts,
            findings=sorted_findings,
            complexity=complexity_out.summary,
            tools=tool_statuses,
            limitations=list(_STATIC_LIMITATIONS),
            analyzed_at=datetime.now(UTC),
        )
