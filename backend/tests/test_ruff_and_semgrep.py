"""Unit tests for Ruff and Semgrep analyzer adapters and fallback behavior."""

import subprocess
from pathlib import Path
from unittest.mock import patch

from app.analyzers.ruff_analyzer import RuffAnalyzer
from app.analyzers.semgrep_analyzer import SemgrepAnalyzer
from app.schemas.analysis import FindingCategory, SeverityLevel


def test_ruff_analyzer_runs_on_real_python_snippet() -> None:
    code = "import sys\n\ndef greet():\n    x = 1\n    return 'hi'\n"
    result = RuffAnalyzer().analyze(code, "example.py")

    assert result.tool_status.available is True
    assert result.tool_status.executed is True
    rule_ids = {f.rule_id for f in result.findings}
    assert "F401" in rule_ids
    assert "F841" in rule_ids


def test_ruff_analyzer_handles_missing_binary_and_timeout() -> None:
    missing = RuffAnalyzer(executable_path="")
    with patch("app.analyzers.ruff_analyzer.shutil.which", return_value=None), patch(
        "app.analyzers.ruff_analyzer.Path.exists", return_value=False
    ):
        res_missing = missing.analyze("x = 1\n", "a.py")
    assert res_missing.tool_status.available is False
    assert res_missing.tool_status.executed is False

    with patch(
        "app.analyzers.ruff_analyzer.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd=["ruff"], timeout=10),
    ):
        res_timeout = RuffAnalyzer(executable_path="ruff").analyze("x = 1\n", "a.py")
    assert res_timeout.tool_status.executed is False
    assert "timed out" in (res_timeout.tool_status.note or "").lower()


def test_semgrep_analyzer_degrades_gracefully_when_unavailable() -> None:
    with patch("app.analyzers.semgrep_analyzer.shutil.which", return_value=None), patch(
        "app.analyzers.semgrep_analyzer.Path.exists", return_value=False
    ):
        result = SemgrepAnalyzer().analyze("eval('1+1')\n", "test.py")

    assert result.tool_status.tool_name == "semgrep"
    assert result.tool_status.available is False
    assert result.tool_status.executed is False
    assert result.findings == []


def test_semgrep_analyzer_parses_mocked_json_and_handles_oserror(tmp_path: Path) -> None:
    rules_file = tmp_path / "rules.yml"
    rules_file.write_text("rules: []\n", encoding="utf-8")

    mock_json = (
        '{"results": [{"check_id": "python-eval-exec", '
        '"start": {"line": 1, "col": 1}, "end": {"line": 1, "col": 10}, '
        '"extra": {"severity": "ERROR", "message": "Avoid eval()"}}]}'
    )
    completed = subprocess.CompletedProcess(
        args=["semgrep"], returncode=1, stdout=mock_json, stderr=""
    )

    analyzer = SemgrepAnalyzer(executable_path="semgrep", rules_path=rules_file)
    with patch("app.analyzers.semgrep_analyzer.subprocess.run", return_value=completed):
        result = analyzer.analyze("eval('1')\n", "test.py")

    assert result.tool_status.executed is True
    assert len(result.findings) == 1
    assert result.findings[0].category == FindingCategory.SECURITY
    assert result.findings[0].severity == SeverityLevel.HIGH
    assert result.findings[0].rule_id == "python-eval-exec"

    with patch(
        "app.analyzers.semgrep_analyzer.subprocess.run",
        side_effect=OSError("blocked by policy"),
    ):
        blocked = analyzer.analyze("eval('1')\n", "test.py")
    assert blocked.tool_status.available is False
    assert blocked.tool_status.executed is False
