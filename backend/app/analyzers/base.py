"""Abstract analyzer interfaces for multi-language static analysis extensibility."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.schemas.analysis import AnalysisFinding, ToolExecutionStatus


@dataclass(slots=True)
class AnalyzerOutput:
    """Internal result container returned by an individual analyzer."""

    tool_status: ToolExecutionStatus
    findings: list[AnalysisFinding] = field(default_factory=list)
    syntax_valid: bool = True


class BaseCodeAnalyzer(ABC):
    """Strategy interface implemented by AST, linter, and security analyzers."""

    @property
    @abstractmethod
    def tool_name(self) -> str:
        """Unique identifier for the underlying analysis tool."""

    @abstractmethod
    def analyze(self, source_code: str, filename: str) -> AnalyzerOutput:
        """Analyze source code and return structured deterministic findings."""
