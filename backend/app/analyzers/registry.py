"""Language analyzer registry supporting clean future extension (Java, C++)."""

from dataclasses import dataclass

from app.analyzers.complexity_analyzer import PythonComplexityAnalyzer
from app.analyzers.python_ast_analyzer import PythonASTAnalyzer
from app.analyzers.ruff_analyzer import RuffAnalyzer
from app.analyzers.semgrep_analyzer import SemgrepAnalyzer
from app.core.exceptions import UnsupportedLanguageError
from app.schemas.common import SupportedLanguage


@dataclass(slots=True)
class PythonAnalyzerBundle:
    """Collection of deterministic analyzers configured for Python."""

    ast_analyzer: PythonASTAnalyzer
    complexity_analyzer: PythonComplexityAnalyzer
    ruff_analyzer: RuffAnalyzer
    semgrep_analyzer: SemgrepAnalyzer


def get_python_analyzer_bundle() -> PythonAnalyzerBundle:
    """Create the default Python analyzer bundle."""
    return PythonAnalyzerBundle(
        ast_analyzer=PythonASTAnalyzer(),
        complexity_analyzer=PythonComplexityAnalyzer(),
        ruff_analyzer=RuffAnalyzer(),
        semgrep_analyzer=SemgrepAnalyzer(),
    )


def ensure_language_supported(language: SupportedLanguage) -> None:
    """Guard entry point so future languages integrate via registry lookup."""
    if language != SupportedLanguage.PYTHON:
        raise UnsupportedLanguageError(language.value)
