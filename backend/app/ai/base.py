"""Abstract AI provider interface decoupling business services from Ollama."""

from abc import ABC, abstractmethod
from typing import Any

from app.schemas.ai import AIStatusResponse


class AIProvider(ABC):
    """Provider-agnostic interface for structured JSON inference and health status."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable identifier of the AI provider (e.g., 'ollama')."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Configured model identifier."""

    @abstractmethod
    def get_status(self) -> AIStatusResponse:
        """Check whether the AI provider and configured model are reachable."""

    @abstractmethod
    def generate_json(self, *, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Execute a prompt and return a size-checked, parsed JSON dictionary."""
