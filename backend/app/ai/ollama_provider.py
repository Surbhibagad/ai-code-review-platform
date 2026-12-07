"""Ollama local HTTP provider implementing AIProvider with timeouts, retries, and size limits."""

from typing import Any

import httpx

from app.ai.base import AIProvider
from app.ai.json_utils import parse_llm_json_object
from app.core.config import Settings
from app.core.exceptions import AIResponseValidationError, AIServiceUnavailableError
from app.core.logging import get_logger
from app.schemas.ai import AIStatusResponse

logger = get_logger(__name__)


class OllamaAIProvider(AIProvider):
    """Local Ollama REST client (`/api/chat` and `/api/tags`) with safe limits."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._base_url = settings.ollama_base_url.rstrip("/")
        self._transport = transport

    @property
    def provider_name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._settings.ollama_model

    def _timeout(self) -> httpx.Timeout:
        return httpx.Timeout(
            timeout=self._settings.ollama_timeout_seconds,
            connect=self._settings.ollama_connect_timeout_seconds,
        )

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self._base_url,
            timeout=self._timeout(),
            transport=self._transport,
        )

    def get_status(self) -> AIStatusResponse:
        """Query Ollama `/api/tags` to inspect reachability and installed models."""
        if not self._settings.ai_enabled:
            return AIStatusResponse(
                enabled=False,
                provider=self.provider_name,
                configured_model=self.model_name,
                base_url=self._base_url,
                reachable=False,
                model_available=False,
                available_models=[],
                detail="AI integration is disabled (AI_ENABLED=false).",
            )

        try:
            with self._client() as client:
                resp = client.get("/api/tags")
                resp.raise_for_status()
                payload = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            return AIStatusResponse(
                enabled=True,
                provider=self.provider_name,
                configured_model=self.model_name,
                base_url=self._base_url,
                reachable=False,
                model_available=False,
                available_models=[],
                detail=f"Ollama service is unreachable at {self._base_url} ({type(exc).__name__}).",
            )

        models_raw = payload.get("models") if isinstance(payload, dict) else []
        model_names = [
            str(item.get("name"))
            for item in (models_raw or [])
            if isinstance(item, dict) and item.get("name")
        ]
        model_found = self.model_name in model_names or any(
            name.split(":", 1)[0] == self.model_name.split(":", 1)[0]
            and (":" not in self.model_name or name == self.model_name)
            for name in model_names
        )

        detail = (
            f"Ollama reachable and model '{self.model_name}' is ready."
            if model_found
            else (
                f"Ollama is reachable, but configured model '{self.model_name}' "
                "was not found locally."
            )
        )
        return AIStatusResponse(
            enabled=True,
            provider=self.provider_name,
            configured_model=self.model_name,
            base_url=self._base_url,
            reachable=True,
            model_available=model_found,
            available_models=model_names,
            detail=detail,
        )

    def generate_json(self, *, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Call Ollama `/api/chat` with bounded retries, response cap, and JSON parsing."""
        if not self._settings.ai_enabled:
            raise AIServiceUnavailableError("AI features are disabled in configuration.")

        max_attempts = self._settings.ollama_max_retries + 1
        last_error: Exception | None = None

        request_body = {
            "model": self.model_name,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.2},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        for attempt in range(1, max_attempts + 1):
            try:
                with self._client() as client:
                    resp = client.post("/api/chat", json=request_body)
                    resp.raise_for_status()
            except httpx.TimeoutException as exc:
                last_error = exc
                logger.warning(
                    "Ollama request timed out (attempt %d/%d)", attempt, max_attempts
                )
                continue
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    raise AIServiceUnavailableError(
                        f"Configured Ollama model '{self.model_name}' is not installed."
                    ) from exc
                last_error = exc
                logger.warning(
                    "Ollama returned HTTP %d (attempt %d/%d)",
                    exc.response.status_code,
                    attempt,
                    max_attempts,
                )
                continue
            except httpx.HTTPError as exc:
                last_error = exc
                logger.warning(
                    "Ollama transport failure %s (attempt %d/%d)",
                    type(exc).__name__,
                    attempt,
                    max_attempts,
                )
                continue

            if len(resp.content) > self._settings.ollama_max_response_bytes:
                raise AIResponseValidationError(
                    f"Ollama HTTP response ({len(resp.content)} bytes) exceeded "
                    f"{self._settings.ollama_max_response_bytes} bytes."
                )

            try:
                envelope = resp.json()
            except ValueError as exc:
                last_error = exc
                logger.warning("Ollama envelope was not valid JSON (attempt %d)", attempt)
                continue

            message = envelope.get("message") if isinstance(envelope, dict) else None
            content = (
                message.get("content")
                if isinstance(message, dict)
                else envelope.get("response")
                if isinstance(envelope, dict)
                else None
            )
            if not isinstance(content, str):
                last_error = AIResponseValidationError(
                    "Ollama response envelope missing text content."
                )
                continue

            try:
                return parse_llm_json_object(
                    content,
                    max_bytes=self._settings.ollama_max_response_bytes,
                )
            except AIResponseValidationError as exc:
                last_error = exc
                logger.warning(
                    "Ollama JSON content validation failed (attempt %d/%d): %s",
                    attempt,
                    max_attempts,
                    exc.message,
                )
                continue

        if isinstance(last_error, AIResponseValidationError):
            raise last_error
        raise AIServiceUnavailableError(
            f"Ollama service unavailable at {self._base_url} after {max_attempts} attempts."
        )
