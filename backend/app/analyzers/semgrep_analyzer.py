"""Semgrep security analyzer integration with graceful host fallback."""

import json
import shutil
import subprocess
import sys
import tempfile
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

_SEMGREP_TIMEOUT_SECONDS = 15
_DEFAULT_RULES_PATH = Path(__file__).parent / "rules" / "python_security.yml"


class SemgrepAnalyzer(BaseCodeAnalyzer):
    """Runs Semgrep against local offline security rules when available."""

    def __init__(
        self,
        executable_path: str | None = None,
        rules_path: Path | None = None,
    ) -> None:
        self._executable_path = executable_path
        self._rules_path = rules_path or _DEFAULT_RULES_PATH

    @property
    def tool_name(self) -> str:
        return "semgrep"

    def _resolve_executable(self) -> str | None:
        if self._executable_path:
            return self._executable_path
        venv_candidate = Path(sys.executable).parent / (
            "semgrep.exe" if sys.platform == "win32" else "semgrep"
        )
        if venv_candidate.exists():
            return str(venv_candidate)
        return shutil.which("semgrep")

    def analyze(self, source_code: str, filename: str) -> AnalyzerOutput:
        """Execute Semgrep with local rules; degrade cleanly if unsupported on host."""
        executable = self._resolve_executable()
        if not executable:
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=False,
                    executed=False,
                    findings_count=0,
                    note=(
                        "Semgrep CLI not installed on this host; "
                        "AST security checks still ran."
                    ),
                )
            )

        if not self._rules_path.exists():
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=False,
                    executed=False,
                    findings_count=0,
                    note="Local Semgrep rules file not found.",
                )
            )

        with tempfile.TemporaryDirectory(prefix="semgrep_scan_") as tmp_dir:
            target_path = Path(tmp_dir) / Path(filename).name
            target_path.write_text(source_code, encoding="utf-8")

            cmd = [
                executable,
                "--config",
                str(self._rules_path),
                "--json",
                "--no-git-ignore",
                "--metrics=off",
                str(target_path),
            ]

            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=_SEMGREP_TIMEOUT_SECONDS,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                logger.warning("Semgrep timed out after %ds", _SEMGREP_TIMEOUT_SECONDS)
                return AnalyzerOutput(
                    tool_status=ToolExecutionStatus(
                        tool_name=self.tool_name,
                        available=True,
                        executed=False,
                        findings_count=0,
                        note=f"Semgrep timed out after {_SEMGREP_TIMEOUT_SECONDS}s.",
                    )
                )
            except OSError as exc:
                logger.warning("Semgrep unavailable in current environment: %s", exc)
                return AnalyzerOutput(
                    tool_status=ToolExecutionStatus(
                        tool_name=self.tool_name,
                        available=False,
                        executed=False,
                        findings_count=0,
                        note="Semgrep binary could not execute on this host OS/policy.",
                    )
                )

        if proc.returncode not in (0, 1):
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=False,
                    executed=False,
                    findings_count=0,
                    note=f"Semgrep exited with status {proc.returncode}.",
                )
            )

        try:
            payload = json.loads(proc.stdout or "{}")
        except json.JSONDecodeError:
            return AnalyzerOutput(
                tool_status=ToolExecutionStatus(
                    tool_name=self.tool_name,
                    available=True,
                    executed=False,
                    findings_count=0,
                    note="Failed to parse Semgrep JSON output.",
                )
            )

        results = payload.get("results") or []
        findings = [self._map_result(item) for item in results if isinstance(item, dict)]
        return AnalyzerOutput(
            tool_status=ToolExecutionStatus(
                tool_name=self.tool_name,
                available=True,
                executed=True,
                findings_count=len(findings),
            ),
            findings=findings,
        )

    def _map_result(self, item: dict) -> AnalysisFinding:
        extra = item.get("extra") or {}
        start = item.get("start") or {}
        end = item.get("end") or {}
        raw_sev = str(extra.get("severity") or "WARNING").upper()

        severity = {
            "ERROR": SeverityLevel.HIGH,
            "WARNING": SeverityLevel.MEDIUM,
            "INFO": SeverityLevel.LOW,
        }.get(raw_sev, SeverityLevel.MEDIUM)

        return AnalysisFinding(
            source_tool=self.tool_name,
            category=FindingCategory.SECURITY,
            severity=severity,
            line_number=start.get("line") if isinstance(start.get("line"), int) else None,
            column_number=start.get("col") if isinstance(start.get("col"), int) else None,
            end_line_number=end.get("line") if isinstance(end.get("line"), int) else None,
            rule_id=str(item.get("check_id") or "SEMGREP"),
            message=str(extra.get("message") or "Semgrep security rule matched."),
            is_deterministic=True,
        )
