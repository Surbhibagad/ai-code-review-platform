"""Safe JSON extraction and validation helpers for LLM outputs."""

import json
import re
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.exceptions import AIResponseValidationError

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)
T = TypeVar("T", bound=BaseModel)


def parse_llm_json_object(raw_text: str, *, max_bytes: int) -> dict[str, Any]:
    """Validate response byte budget and parse a JSON object from raw LLM text."""
    encoded_len = len(raw_text.encode("utf-8", errors="replace"))
    if encoded_len > max_bytes:
        raise AIResponseValidationError(
            f"AI response size ({encoded_len} bytes) exceeded limit of {max_bytes} bytes."
        )

    cleaned = raw_text.strip()
    if not cleaned:
        raise AIResponseValidationError("AI provider returned an empty response.")

    fence_match = _CODE_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise AIResponseValidationError("AI response did not contain valid JSON.") from None
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise AIResponseValidationError(
                f"Failed to parse AI JSON payload: {exc.msg}"
            ) from exc

    if not isinstance(parsed, dict):
        raise AIResponseValidationError("AI JSON response must be a JSON object.")

    return parsed


def validate_structured_model(
    data: dict[str, Any],
    schema_cls: type[T],
) -> T:
    """Validate parsed JSON dictionary against a strict Pydantic schema."""
    try:
        return schema_cls.model_validate(data)
    except ValidationError as exc:
        raise AIResponseValidationError(
            f"AI response did not match expected schema {schema_cls.__name__}."
        ) from exc
