"""AST-guided and AI-assisted Pytest unit test generator service."""

import ast
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.ai.base import AIProvider
from app.ai.json_utils import validate_structured_model
from app.ai.prompts import build_test_generation_prompts
from app.analyzers.registry import ensure_language_supported
from app.core.config import Settings
from app.core.exceptions import (
    AIResponseValidationError,
    AIServiceUnavailableError,
    InvalidFileUploadError,
    PayloadTooLargeError,
    ResourceNotFoundError,
)
from app.core.logging import get_logger
from app.models.generated_test import GeneratedTest
from app.models.submission import CodeSubmission
from app.models.user import User
from app.schemas.testing import (
    GeneratedTestsAIOutput,
    TestCaseCategory,
    TestCaseSuggestion,
    TestGenerateRequest,
    TestGenerateResponse,
)
from app.utils.validators import compute_sha256, count_lines, sanitize_filename

logger = get_logger(__name__)


@dataclass(slots=True)
class _FunctionSpec:
    name: str
    params: list[tuple[str, str | None]]
    signature_str: str


class TestGeneratorService:
    """Identifies Python functions and generates categorized Pytest suggestions."""

    def __init__(self, settings: Settings, provider: AIProvider) -> None:
        self._settings = settings
        self._provider = provider

    def generate_tests(
        self,
        db: Session,
        user: User,
        payload: TestGenerateRequest,
    ) -> TestGenerateResponse:
        """Analyze source code, generate Pytest suggestions/code, and persist draft."""
        ensure_language_supported(payload.language)

        encoded = payload.source_code.encode("utf-8")
        if len(encoded) > self._settings.max_code_size_bytes:
            raise PayloadTooLargeError(
                f"Source code exceeds limit of {self._settings.max_code_size_bytes} bytes.",
                max_bytes=self._settings.max_code_size_bytes,
            )

        filename = sanitize_filename(payload.filename) or "target_module.py"
        if not filename.lower().endswith(".py"):
            raise InvalidFileUploadError("Python test generation requires a '.py' filename.")

        try:
            tree = ast.parse(payload.source_code, filename=filename)
        except SyntaxError as exc:
            raise InvalidFileUploadError(
                f"Cannot generate unit tests due to Python syntax error on line {exc.lineno or 1}: {exc.msg}"
            ) from exc

        func_specs = _extract_top_level_functions(tree)
        detected_names = [fn.name for fn in func_specs]

        suggested_cases, pytest_code = _build_deterministic_tests(func_specs)
        ai_used = False
        ai_model: str | None = None
        ai_notice: str | None = None

        if payload.use_ai and self._settings.ai_enabled:
            sys_p, usr_p = build_test_generation_prompts(
                language=payload.language.value,
                filename=filename,
                source_code=payload.source_code,
                function_signatures=[fn.signature_str for fn in func_specs],
            )
            try:
                raw = self._provider.generate_json(system_prompt=sys_p, user_prompt=usr_p)
                ai_out = validate_structured_model(raw, GeneratedTestsAIOutput)
                ast.parse(ai_out.pytest_code)
                suggested_cases = [
                    TestCaseSuggestion(
                        name=item.name,
                        category=item.category,
                        target_function=item.target_function,
                        description=item.description,
                        sample_input=item.sample_input,
                        expected_behavior=item.expected_behavior,
                        is_deterministic=False,
                    )
                    for item in ai_out.suggested_cases
                ] or suggested_cases
                pytest_code = ai_out.pytest_code
                ai_used = True
                ai_model = self._provider.model_name
            except (AIServiceUnavailableError, AIResponseValidationError) as exc:
                logger.warning("Test generation AI fallback: %s", exc.message)
                ai_notice = (
                    f"AI test generation unavailable ({exc.message}). "
                    "Generated deterministic AST-based Pytest suite."
                )
            except SyntaxError as exc:
                logger.warning("AI generated invalid Python test syntax: %s", exc.msg)
                ai_notice = (
                    "AI generated test code with invalid Python syntax; "
                    "fell back to deterministic AST-based Pytest suite."
                )
        elif payload.use_ai and not self._settings.ai_enabled:
            ai_notice = (
                "AI test generation skipped because AI_ENABLED is false. "
                "Generated deterministic AST-based Pytest suite."
            )
        else:
            ai_notice = "AI test generation skipped by request (use_ai=false)."

        try:
            submission_id = payload.submission_id
            if submission_id is not None:
                sub = db.get(CodeSubmission, submission_id)
                if sub is None or sub.user_id != user.id:
                    raise ResourceNotFoundError(
                        f"Code submission '{submission_id}' was not found."
                    )
            else:
                sub = CodeSubmission(
                    user_id=user.id,
                    project_id=None,
                    language=payload.language.value,
                    filename=filename,
                    source_code=payload.source_code,
                    code_hash=compute_sha256(payload.source_code),
                    line_count=count_lines(payload.source_code),
                    byte_size=len(encoded),
                )
                db.add(sub)
                db.flush()
                submission_id = sub.id

            gen_test = GeneratedTest(
                submission_id=submission_id,
                review_id=payload.review_id,
                test_code=pytest_code,
                validation_status="pending",
                execution_report=None,
            )
            db.add(gen_test)
            db.commit()
            db.refresh(gen_test)
        except Exception:
            db.rollback()
            raise

        return TestGenerateResponse(
            generated_test_id=gen_test.id,
            submission_id=submission_id,
            language=payload.language,
            filename=filename,
            detected_functions=detected_names,
            suggested_cases=suggested_cases,
            pytest_code=pytest_code,
            syntax_valid=True,
            ai_used=ai_used,
            ai_model=ai_model,
            ai_notice=ai_notice,
            validation_status=gen_test.validation_status,
            created_at=gen_test.created_at,
        )


def _extract_top_level_functions(tree: ast.Module) -> list[_FunctionSpec]:
    specs: list[_FunctionSpec] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            params: list[tuple[str, str | None]] = []
            for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                ann = ast.unparse(arg.annotation) if arg.annotation is not None else None
                params.append((arg.arg, ann))
            sig_parts = [
                f"{name}: {ann}" if ann else name for name, ann in params
            ]
            ret = f" -> {ast.unparse(node.returns)}" if node.returns is not None else ""
            specs.append(
                _FunctionSpec(
                    name=node.name,
                    params=params,
                    signature_str=f"def {node.name}({', '.join(sig_parts)}){ret}",
                )
            )
    return specs


def _sample_value_for_type(annotation: str | None, *, mode: str) -> str:
    ann = (annotation or "").lower()
    if mode == "invalid":
        if "int" in ann or "float" in ann:
            return "'invalid_number'"
        if "str" in ann:
            return "None"
        if "list" in ann or "sequence" in ann:
            return "None"
        if "dict" in ann:
            return "None"
        return "None"

    if mode == "boundary":
        if "int" in ann:
            return "0"
        if "float" in ann:
            return "0.0"
        if "str" in ann:
            return "''"
        if "list" in ann or "sequence" in ann:
            return "[]"
        if "dict" in ann:
            return "{}"
        if "bool" in ann:
            return "False"
        return "None"

    # normal
    if "int" in ann:
        return "1"
    if "float" in ann:
        return "1.5"
    if "str" in ann:
        return "'sample'"
    if "list" in ann or "sequence" in ann:
        return "[1, 2, 3]"
    if "dict" in ann:
        return "{'key': 'value'}"
    if "bool" in ann:
        return "True"
    return "1"


def _build_deterministic_tests(
    specs: list[_FunctionSpec],
) -> tuple[list[TestCaseSuggestion], str]:
    if not specs:
        suggestions = [
            TestCaseSuggestion(
                name="test_module_imports_cleanly",
                category=TestCaseCategory.NORMAL,
                target_function="<module>",
                description="Verify target_module imports without raising runtime errors.",
                sample_input="(module import)",
                expected_behavior="Module imports cleanly.",
                is_deterministic=True,
            )
        ]
        code = (
            "import target_module\n\n\n"
            "def test_module_imports_cleanly() -> None:\n"
            "    assert target_module is not None\n"
        )
        return suggestions, code

    suggestions: list[TestCaseSuggestion] = []
    imported = ", ".join(fn.name for fn in specs)
    lines: list[str] = [
        "import pytest",
        f"from target_module import {imported}",
        "",
    ]

    for fn in specs:
        normal_args = ", ".join(
            _sample_value_for_type(ann, mode="normal") for _, ann in fn.params
        )
        boundary_args = ", ".join(
            _sample_value_for_type(ann, mode="boundary") for _, ann in fn.params
        )
        invalid_args = ", ".join(
            _sample_value_for_type(ann, mode="invalid") for _, ann in fn.params
        )

        normal_name = f"test_{fn.name}_normal_case"
        boundary_name = f"test_{fn.name}_boundary_case"
        invalid_name = f"test_{fn.name}_invalid_input"

        suggestions.extend(
            [
                TestCaseSuggestion(
                    name=normal_name,
                    category=TestCaseCategory.NORMAL,
                    target_function=fn.name,
                    description=f"Verify '{fn.name}' handles typical representative inputs.",
                    sample_input=f"{fn.name}({normal_args})",
                    expected_behavior="Returns expected valid output.",
                    is_deterministic=True,
                ),
                TestCaseSuggestion(
                    name=boundary_name,
                    category=TestCaseCategory.BOUNDARY,
                    target_function=fn.name,
                    description=f"Verify '{fn.name}' handles edge/empty/zero boundary inputs.",
                    sample_input=f"{fn.name}({boundary_args})",
                    expected_behavior="Handles empty or zero boundary cleanly without crashing.",
                    is_deterministic=True,
                ),
                TestCaseSuggestion(
                    name=invalid_name,
                    category=TestCaseCategory.INVALID_INPUT,
                    target_function=fn.name,
                    description=f"Verify '{fn.name}' fails safely or raises on invalid input types.",
                    sample_input=f"{fn.name}({invalid_args})",
                    expected_behavior="Raises TypeError/ValueError or returns guarded error.",
                    is_deterministic=True,
                ),
            ]
        )

        lines.extend(
            [
                "",
                f"def {normal_name}() -> None:",
                f"    result = {fn.name}({normal_args})",
                "    assert result is not None  # TODO: assert exact expected value",
                "",
                "",
                f"def {boundary_name}() -> None:",
                f"    # Boundary input check; adjust expected behavior for {fn.name}",
                f"    result = {fn.name}({boundary_args})",
                "    assert result is not None or result is None",
                "",
                "",
                f"def {invalid_name}() -> None:",
                "    with pytest.raises((TypeError, ValueError, ZeroDivisionError)):",
                f"        {fn.name}({invalid_args})",
                "",
            ]
        )

    return suggestions, "\n".join(lines).rstrip() + "\n"
