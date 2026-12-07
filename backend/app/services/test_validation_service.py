"""Validation service for generated Pytest suites (syntax, AST structure, sandbox)."""

import ast
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.analyzers.registry import ensure_language_supported
from app.core.config import Settings
from app.core.exceptions import PayloadTooLargeError, ResourceNotFoundError
from app.models.generated_test import GeneratedTest
from app.models.user import User
from app.schemas.testing import (
    SandboxExecutionReport,
    TestValidateRequest,
    TestValidateResponse,
)
from app.services.sandbox_runner import DockerSandboxRunner


class TestValidationService:
    """Validates Python test syntax, structure, and optionally executes inside Docker."""

    def __init__(
        self,
        settings: Settings,
        sandbox_runner: DockerSandboxRunner | None = None,
    ) -> None:
        self._settings = settings
        self._sandbox_runner = sandbox_runner or DockerSandboxRunner(settings=settings)

    def validate_tests(
        self,
        db: Session,
        user: User,
        payload: TestValidateRequest,
    ) -> TestValidateResponse:
        """Validate syntax + test structure, optionally execute in Docker, and update DB."""
        ensure_language_supported(payload.language)

        for label, code in (("source_code", payload.source_code), ("test_code", payload.test_code)):
            if len(code.encode("utf-8")) > self._settings.max_code_size_bytes:
                raise PayloadTooLargeError(
                    f"{label} exceeds limit of {self._settings.max_code_size_bytes} bytes.",
                    max_bytes=self._settings.max_code_size_bytes,
                )

        gen_row: GeneratedTest | None = None
        if payload.generated_test_id is not None:
            gen_row = db.get(GeneratedTest, payload.generated_test_id)
            if gen_row is None or gen_row.submission.user_id != user.id:
                raise ResourceNotFoundError(
                    f"Generated test '{payload.generated_test_id}' was not found."
                )

        validation_errors: list[str] = []
        source_syntax_valid = True
        test_syntax_valid = True
        test_tree: ast.Module | None = None

        try:
            ast.parse(payload.source_code)
        except SyntaxError as exc:
            source_syntax_valid = False
            validation_errors.append(
                f"Source code syntax error at line {exc.lineno or 1}: {exc.msg}"
            )

        try:
            test_tree = ast.parse(payload.test_code)
        except SyntaxError as exc:
            test_syntax_valid = False
            validation_errors.append(
                f"Test code syntax error at line {exc.lineno or 1}: {exc.msg}"
            )

        discovered_tests: list[str] = []
        test_structure_valid = False
        if test_tree is not None:
            discovered_tests, structure_errors = _inspect_pytest_structure(test_tree)
            validation_errors.extend(structure_errors)
            test_structure_valid = len(discovered_tests) > 0 and len(structure_errors) == 0

        if not (source_syntax_valid and test_syntax_valid):
            status_val = "syntax_error"
            report = SandboxExecutionReport(
                sandbox_enabled=self._settings.sandbox_enabled,
                docker_available=False,
                executed=False,
                notice="Skipped sandbox execution because Python syntax validation failed.",
            )
        elif not test_structure_valid:
            status_val = "invalid_structure"
            report = SandboxExecutionReport(
                sandbox_enabled=self._settings.sandbox_enabled,
                docker_available=False,
                executed=False,
                notice="Skipped sandbox execution because test structure validation failed.",
            )
        elif not payload.run_in_sandbox:
            status_val = "syntax_valid"
            report = SandboxExecutionReport(
                sandbox_enabled=self._settings.sandbox_enabled,
                docker_available=False,
                executed=False,
                notice="Static syntax and test-structure validation passed (sandbox run not requested).",
            )
        else:
            report = self._sandbox_runner.run_pytest(
                source_code=payload.source_code,
                test_code=payload.test_code,
            )
            if report.timed_out:
                status_val = "timeout"
            elif not report.executed:
                status_val = "syntax_valid"
            elif report.exit_code == 0 and report.failed_count == 0 and report.error_count == 0:
                status_val = "passed"
            else:
                status_val = "failed"

        if gen_row is not None:
            try:
                gen_row.test_code = payload.test_code
                gen_row.validation_status = status_val
                gen_row.execution_report = report.model_dump(mode="json")
                db.commit()
            except Exception:
                db.rollback()
                raise

        return TestValidateResponse(
            generated_test_id=gen_row.id if gen_row is not None else None,
            source_syntax_valid=source_syntax_valid,
            test_syntax_valid=test_syntax_valid,
            test_structure_valid=test_structure_valid,
            discovered_test_functions=discovered_tests,
            validation_errors=validation_errors,
            validation_status=status_val,
            execution_report=report,
            validated_at=datetime.now(UTC),
        )


def _inspect_pytest_structure(tree: ast.Module) -> tuple[list[str], list[str]]:
    discovered: list[str] = []
    errors: list[str] = []

    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            discovered.append(node.name)
            if not _has_assertion_or_raises(node):
                errors.append(
                    f"Test function '{node.name}' does not contain an 'assert' or 'pytest.raises' check."
                )
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                    full_name = f"{node.name}.{item.name}"
                    discovered.append(full_name)
                    if not _has_assertion_or_raises(item):
                        errors.append(
                            f"Test method '{full_name}' does not contain an 'assert' or 'pytest.raises' check."
                        )

    if not discovered:
        errors.append("No Pytest test functions (`def test_*`) or `Test*` methods were found.")

    return discovered, errors


def _has_assertion_or_raises(func_node: ast.FunctionDef) -> bool:
    for child in ast.walk(func_node):
        if isinstance(child, ast.Assert):
            return True
        if isinstance(child, ast.Call):
            if isinstance(child.func, ast.Attribute) and child.func.attr == "raises":
                return True
            if isinstance(child.func, ast.Name) and child.func.id == "raises":
                return True
    return False
