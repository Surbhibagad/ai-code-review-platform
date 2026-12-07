"""Deterministic traceback parser and AI-assisted debugging service."""

import re
from typing import Any

from sqlalchemy.orm import Session

from app.ai.base import AIProvider
from app.ai.json_utils import validate_structured_model
from app.ai.prompts import build_debug_explain_prompts
from app.analyzers.registry import ensure_language_supported
from app.core.config import Settings
from app.core.exceptions import (
    AIResponseValidationError,
    AIServiceUnavailableError,
    PayloadTooLargeError,
    ResourceNotFoundError,
)
from app.core.logging import get_logger
from app.models.debugging import DebuggingSession
from app.models.submission import CodeSubmission
from app.models.user import User
from app.schemas.debugging import (
    DebugAIOutput,
    DebugExplainRequest,
    DebugExplainResponse,
    StackFrame,
)

logger = get_logger(__name__)

_FRAME_RE = re.compile(
    r'File\s+"([^"]+)",\s+line\s+(\d+),\s+in\s+([^\r\n]+)'
)
_ERROR_TYPE_RE = re.compile(
    r"\b([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception|Warning))\s*:"
)

_PYTHON_ERROR_GUIDES: dict[str, tuple[str, str, list[str]]] = {
    "TypeError": (
        "An operation or function was applied to an object of an incompatible data type (or with the wrong number of arguments).",
        "A variable has an unexpected type (for example `None`, `str` instead of `int`, or a non-callable object was called).",
        [
            "Print or inspect `type(var)` on the operands involved at the failing line.",
            "Guard against `None` returns before indexing, iterating, or performing arithmetic.",
            "Verify function call argument counts and keyword names match the function signature.",
        ],
    ),
    "ValueError": (
        "An operation or function received an argument of the right type, but an inappropriate value.",
        "Input parsing or conversion failed (e.g., `int('abc')`, unpacking wrong number of items, or domain constraint failure).",
        [
            "Validate user/input strings before calling `int()`, `float()`, or `datetime.strptime()`.",
            "Check collection lengths before tuple unpacking.",
            "Raise or handle explicit validation errors at function boundaries.",
        ],
    ),
    "IndexError": (
        "A sequence (list, tuple, or string) was indexed with an out-of-range position.",
        "An index reached `len(seq)` (off-by-one) or accessed index `0` on an empty sequence.",
        [
            "Check `if seq:` or `0 <= idx < len(seq)` before indexing.",
            "Verify loop bounds (`range(len(seq))` vs `range(len(seq) + 1)`).",
            "Handle empty collections explicitly before accessing `seq[0]` or `seq[-1]`.",
        ],
    ),
    "KeyError": (
        "A dictionary lookup tried to access a key that does not exist in the dict.",
        "Expected key was missing, misspelled, or only conditionally populated.",
        [
            "Use `mapping.get(key, default)` instead of `mapping[key]` when a key is optional.",
            "Check `if key in mapping:` or use `collections.defaultdict` for accumulation.",
            "Verify exact key spelling and casing.",
        ],
    ),
    "AttributeError": (
        "Code tried to read or call an attribute/method that does not exist on the target object.",
        "Often caused by calling a method on `None` (`'NoneType' object has no attribute ...`) or confusing object types.",
        [
            "Check if an earlier lookup returned `None` (e.g., `dict.get()`, `re.search()`, or a function missing `return`).",
            "Verify the object type and attribute spelling.",
        ],
    ),
    "NameError": (
        "A variable or function name was referenced before it was defined in the current scope.",
        "Typo in identifier name, missing import, or variable defined only inside an `if`/`try` branch that did not run.",
        [
            "Check spelling and capitalization of the variable/function name.",
            "Ensure the variable is initialized before conditional branches or imported at module top.",
        ],
    ),
    "ImportError": (
        "Python could not import the requested module or symbol from a module.",
        "Missing dependency in the active virtual environment, misspelled symbol name, or circular import.",
        [
            "Verify the package is installed in the active `.venv`.",
            "Check for circular imports between modules and confirm the exported symbol name.",
        ],
    ),
    "ModuleNotFoundError": (
        "Python could not locate the specified module on `sys.path`.",
        "The package is not installed in the active virtual environment or the module path is incorrect.",
        [
            "Activate the project virtual environment and install the missing package.",
            "Verify relative vs absolute import paths and `__init__.py` files.",
        ],
    ),
    "ZeroDivisionError": (
        "A division (`/`, `//`) or modulo (`%`) operation had `0` (or `0.0`) as the denominator.",
        "Denominator came from an empty collection (`len(items) == 0`) or unvalidated numeric input.",
        [
            "Guard the division with `if denominator == 0:` and handle the zero case explicitly.",
            "For averages, check `if not items: return 0.0` before dividing by `len(items)`.",
        ],
    ),
    "SyntaxError": (
        "Python could not parse the source code due to invalid grammar or indentation.",
        "Missing colon `:`, unmatched parentheses/quotes, or inconsistent indentation.",
        [
            "Inspect the reported line and the line immediately above it for unclosed `(`, `[`, `{`, or quotes.",
            "Ensure `def`, `if`, `for`, `while`, and `class` headers end with `:`.",
        ],
    ),
    "RecursionError": (
        "Maximum recursion depth was exceeded because recursive calls did not reach a base case.",
        "Missing, unreachable, or non-converging base case in a recursive function.",
        [
            "Verify the base case terminates for all valid and boundary inputs (e.g., `n <= 0`).",
            "Ensure each recursive step strictly shrinks the problem toward the base case, or convert to an iterative loop.",
        ],
    ),
}


class DebuggingService:
    """Combines deterministic traceback analysis with optional local AI explanations."""

    def __init__(self, settings: Settings, provider: AIProvider) -> None:
        self._settings = settings
        self._provider = provider

    def explain_error(
        self,
        db: Session,
        user: User,
        payload: DebugExplainRequest,
    ) -> DebugExplainResponse:
        """Analyze an error message + optional stack trace/code and persist session."""
        ensure_language_supported(payload.language)

        if payload.source_code is not None:
            encoded = payload.source_code.encode("utf-8")
            if len(encoded) > self._settings.max_code_size_bytes:
                raise PayloadTooLargeError(
                    f"Source code exceeds limit of {self._settings.max_code_size_bytes} bytes.",
                    max_bytes=self._settings.max_code_size_bytes,
                )

        if payload.submission_id is not None:
            sub = db.get(CodeSubmission, payload.submission_id)
            if sub is None or sub.user_id != user.id:
                raise ResourceNotFoundError(
                    f"Code submission '{payload.submission_id}' was not found."
                )

        frames = _parse_stack_frames(payload.stack_trace)
        error_type = _extract_error_type(payload.error_message, payload.stack_trace)
        origin_line = frames[-1].line_number if frames else None
        origin_context = _extract_source_context(payload.source_code, origin_line)

        det_explanation, det_root_cause, det_fixes = _deterministic_diagnostics(
            error_type=error_type,
            error_message=payload.error_message,
            frames=frames,
        )

        explanation = det_explanation
        likely_root_cause = det_root_cause
        suggested_fixes = list(det_fixes)
        corrected_code: str | None = None
        change_explanation: str | None = None
        ai_used = False
        ai_model: str | None = None
        ai_notice: str | None = None

        if payload.use_ai and self._settings.ai_enabled:
            sys_p, usr_p = build_debug_explain_prompts(
                language=payload.language.value,
                error_type=error_type,
                error_message=payload.error_message,
                stack_trace=payload.stack_trace,
                source_code=payload.source_code,
                deterministic_hint=f"{det_explanation} {det_root_cause}",
            )
            try:
                raw = self._provider.generate_json(system_prompt=sys_p, user_prompt=usr_p)
                validated = validate_structured_model(raw, DebugAIOutput)
                explanation = validated.explanation
                likely_root_cause = validated.likely_root_cause
                if validated.suggested_fixes:
                    suggested_fixes = validated.suggested_fixes
                corrected_code = validated.corrected_code
                change_explanation = validated.change_explanation
                ai_used = True
                ai_model = self._provider.model_name
            except (AIServiceUnavailableError, AIResponseValidationError) as exc:
                logger.warning("Debug AI fallback: %s", exc.message)
                ai_notice = (
                    f"AI debugging unavailable ({exc.message}). "
                    "Showing deterministic error and traceback analysis."
                )
        elif payload.use_ai and not self._settings.ai_enabled:
            ai_notice = (
                "AI debugging skipped because AI_ENABLED is false. "
                "Showing deterministic error and traceback analysis."
            )
        else:
            ai_notice = "AI debugging skipped by request (use_ai=false)."

        result_payload: dict[str, Any] = {
            "frames": [f.model_dump(mode="json") for f in frames],
            "origin_line": origin_line,
            "origin_context": origin_context,
            "explanation": explanation,
            "likely_root_cause": likely_root_cause,
            "suggested_fixes": suggested_fixes,
            "corrected_code": corrected_code,
            "change_explanation": change_explanation,
            "ai_model": ai_model,
            "ai_notice": ai_notice,
        }

        session_row = DebuggingSession(
            user_id=user.id,
            submission_id=payload.submission_id,
            language=payload.language.value,
            error_type=error_type,
            error_message=payload.error_message,
            stack_trace=payload.stack_trace,
            analysis_result=result_payload,
            ai_used=ai_used,
        )
        try:
            db.add(session_row)
            db.commit()
            db.refresh(session_row)
        except Exception:
            db.rollback()
            raise

        return DebugExplainResponse(
            session_id=session_row.id,
            language=payload.language,
            error_type=error_type,
            error_message=payload.error_message,
            frames=frames,
            origin_line=origin_line,
            origin_context=origin_context,
            explanation=explanation,
            likely_root_cause=likely_root_cause,
            suggested_fixes=suggested_fixes,
            corrected_code=corrected_code,
            change_explanation=change_explanation,
            ai_used=ai_used,
            ai_model=ai_model,
            ai_notice=ai_notice,
            is_deterministic=not ai_used,
            created_at=session_row.created_at,
        )


def _parse_stack_frames(stack_trace: str | None) -> list[StackFrame]:
    if not stack_trace:
        return []
    lines = stack_trace.splitlines()
    frames: list[StackFrame] = []
    for idx, line in enumerate(lines):
        match = _FRAME_RE.search(line)
        if not match:
            continue
        code_line: str | None = None
        if idx + 1 < len(lines):
            candidate = lines[idx + 1].strip()
            if candidate and not candidate.startswith("File ") and not _ERROR_TYPE_RE.match(candidate):
                code_line = candidate
        frames.append(
            StackFrame(
                filename=match.group(1),
                line_number=max(1, int(match.group(2))),
                function_name=match.group(3).strip(),
                code_line=code_line,
            )
        )
    return frames


def _extract_error_type(error_message: str, stack_trace: str | None) -> str:
    for text in (error_message, stack_trace or ""):
        matches = _ERROR_TYPE_RE.findall(text)
        if matches:
            return matches[-1]
        for known in _PYTHON_ERROR_GUIDES:
            if known in text:
                return known
    return "RuntimeError"


def _extract_source_context(source_code: str | None, line_number: int | None) -> str | None:
    if not source_code or line_number is None:
        return None
    lines = source_code.splitlines()
    if line_number < 1 or line_number > len(lines):
        return None
    start = max(1, line_number - 2)
    end = min(len(lines), line_number + 2)
    return "\n".join(
        f"{'>' if ln == line_number else ' '} {ln:4d} | {lines[ln - 1]}"
        for ln in range(start, end + 1)
    )


def _deterministic_diagnostics(
    *,
    error_type: str,
    error_message: str,
    frames: list[StackFrame],
) -> tuple[str, str, list[str]]:
    guide = _PYTHON_ERROR_GUIDES.get(error_type)
    origin = (
        f" Error originated in `{frames[-1].function_name}` at `{frames[-1].filename}:{frames[-1].line_number}`."
        if frames
        else ""
    )

    if guide is None:
        return (
            f"{error_type}: {error_message}.{origin}",
            "Inspect the failing expression and input types/values at the deepest stack frame.",
            [
                "Inspect variable values immediately before the failing line.",
                "Add explicit input/boundary validation and write a minimal failing unit test.",
            ],
        )

    explanation, root_cause, fixes = guide
    detail = f"{explanation}{origin}"
    if "NoneType" in error_message:
        root_cause = (
            "A value evaluated to `None` instead of the expected object "
            "(for example from a failed lookup or a function missing `return`)."
        )
    return detail, root_cause, fixes
