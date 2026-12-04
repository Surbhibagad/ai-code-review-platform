"""Ruff static linter integration via subprocess JSON output."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from app.analyzers.base import AnalyzerOutput, BaseCodeAnalyzer
from app.core.logging import get_logger
from app.schemas.analysis import (
    AnalysisFinding,
    FindingCategory,
    SeverityLevel,
    ToolExecutionStatus,
)

logger = get_logger(__name__)

_RUFF_TIMEOUT_SECONDS = 10
_RUFF_RULE_SELECT = "E,F,W,B,S,UP,SIM"


class RuffAnalyzer(BaseCodeAnalyzer):
    """Runs Ruff in-memory via stdin and maps JSON diagnostics to AnalysisFinding."""

    def __init__(self, executable_path: str | None = None) -> None:
        self._executable_path = executable_path

    @property
    def tool_name(self) -> str:
        return "ruff"

    def _resolve_executable(self) -> str | None:
        if self._executable_path:
            return self._executable_path
        venv_candidate = Path(sys.executable).parent / (
            "ruff.exe" if sys.platform == "win32" else "ruff"
        )
        if venv_candidate.exists():
            return str(venv_candidate)
        return shutil.which("ruff")

    def analyze(self, source_code: str, filename: str) -> AnalyzerOutput:
        """Execute Ruff on source_code via stdin without writing temporary files."""
        executable = self._resolve_executable()
        if not executable:
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=False,
                    executed=False,
                    findings_count=0,
                    note="Ruff executable not found; skipped Ruff checks.",
                )
            )

        cmd = [
            executable,
            "check",
            "--stdin-filename",
            filename,
            "--output-format",
            "json",
            "--select",
            _RUFF_RULE_SELECT,
            "--no-cache",
            "-",
        ]

        try:
            proc = subprocess.run(
                cmd,
                input=source_code,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=_RUFF_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            logger.warning("Ruff timed out after %ds", _RUFF_TIMEOUT_SECONDS)
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=True,
                    executed=False,
                    findings_count=0,
                    note=f"Ruff timed out after {_RUFF_TIMEOUT_SECONDS}s.",
                )
            )
        except OSError as exc:
            logger.warning("Failed to launch Ruff: %s", exc)
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=False,
                    executed=False,
                    findings_count=0,
                    note="Ruff could not be executed in this environment.",
                )
            )

        if proc.returncode not in (0, 1):
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=True,
                    executed=False,
                    findings_count=0,
                    note=f"Ruff exited with unexpected status {proc.returncode}.",
                )
            )

        raw_stdout = proc.stdout.strip()
        if not raw_stdout:
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=True,
                    executed=True,
                    findings_count=0,
                )
            )

        try:
            items = json.loads(raw_stdout)
        except json.JSONDecodeError:
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=True,
                    executed=False,
                    findings_count=0,
                    note="Failed to parse Ruff JSON output.",
                )
            )

        findings = [self._map_diagnostic(item) for item in items if isinstance(item, dict)]
        return AnalyzerOutput(
            tool_status=ToolExecutionStatus(
                tool_name=self.tool_name,
                available=True,
                executed=True,
                findings_count=len(findings),
            ),
            findings=findings,
        )

    def _map_diagnostic(self, item: dict) -> AnalysisFinding:
        code = str(item.get("code") or "RUFF")
        location = item.get("location") or {}
        end_location = item.get("end_location") or {}
        fix = item.get("fix") or {}

        category, severity = _classify_ruff_rule(code)
        suggestion = fix.get("message") if isinstance(fix, dict) else None

        return AnalysisFinding(
            source_tool=self.tool_name,
            category=category,
            severity=severity,
            line_number=_positive_int(location.get("row")),
            column_number=_positive_int(location.get("column")),
            end_line_number=_positive_int(end_location.get("row")),
            rule_id=code,
            message=str(item.get("message") or "Ruff diagnostic"),
            suggestion=str(suggestion) if suggestion else None,
            is_deterministic=True,
        )


def _positive_int(value: object) -> int | None:
    if isinstance(value, int) and value >= 1:
        return value
    return None


def _classify_ruff_rule(code: str) -> tuple[FindingCategory, SeverityLevel]:
    if code == "E999" or code == "invalid-syntax":
        return FindingCategory.SYNTAX, SeverityLevel.CRITICAL
    if code.startswith("S"):
        return FindingCategory.SECURITY, SeverityLevel.HIGH
    if code in {"F401", "F841"}:
        return FindingCategory.UNUSED_CODE, SeverityLevel.LOW
    if code.startswith(("F", "B")):
        return FindingCategory.BUG_RISK, SeverityLevel.MEDIUM
    if code.startswith(("SIM", "UP")):
        return FindingCategory.CODE_QUALITY, SeverityLevel.LOW
    return FindingCategory.CODE_QUALITY, SeverityLevel.LOW
