"""Unit and integration tests for unit test generation and isolated validation."""

import json
import subprocess
from collections.abc import Generator
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.ollama_provider import OllamaAIProvider
from app.api.dependencies import get_ai_provider
from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.main import create_app
from app.services.sandbox_runner import DockerSandboxRunner


def test_generate_tests_deterministic_categories_and_persistence(client: TestClient) -> None:
    code = (
        "def divide(a: int, b: int) -> float:\n"
        "    if b == 0:\n"
        "        raise ValueError('b cannot be zero')\n"
        "    return a / b\n"
    )
    resp = client.post(
        "/api/v1/tests/generate",
        json={"source_code": code, "language": "python", "filename": "calc.py", "use_ai": False},
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["detected_functions"] == ["divide"]
    assert body["syntax_valid"] is True
    assert body["validation_status"] == "pending"
    categories = {c["category"] for c in body["suggested_cases"]}
    assert categories == {"normal", "boundary", "invalid_input"}
    assert "from target_module import divide" in body["pytest_code"]


def test_generate_tests_falls_back_when_ai_emits_invalid_syntax(
    test_settings: Settings,
    db_session: Session,
) -> None:
    ai_settings = test_settings.model_copy(update={"ai_enabled": True})

    def bad_syntax_handler(_request: httpx.Request) -> httpx.Response:
        payload = {
            "suggested_cases": [
                {
                    "name": "test_add_normal",
                    "category": "normal",
                    "target_function": "add",
                    "description": "Adds two numbers",
                    "sample_input": "add(1, 2)",
                    "expected_behavior": "3",
                }
            ],
            "pytest_code": "def test_broken(:\n    assert True\n",
        }
        return httpx.Response(200, json={"message": {"content": json.dumps(payload)}})

    app = create_app(settings=ai_settings)
    app.dependency_overrides[get_settings] = lambda: ai_settings
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_ai_provider] = lambda: OllamaAIProvider(
        ai_settings, transport=httpx.MockTransport(bad_syntax_handler)
    )

    with TestClient(app, raise_server_exceptions=False) as tc:
        resp = tc.post(
            "/api/v1/tests/generate",
            json={"source_code": "def add(a: int, b: int) -> int:\n    return a + b\n"},
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ai_used"] is False
        assert body["syntax_valid"] is True
        assert "invalid Python syntax" in (body["ai_notice"] or "")


def test_validate_tests_checks_syntax_structure_and_non_execution_fallback(
    client: TestClient,
) -> None:
    # 1. Syntax error
    syn_err = client.post(
        "/api/v1/tests/validate",
        json={
            "source_code": "def add(a, b): return a + b\n",
            "test_code": "def test_bad(:\n    assert True\n",
        },
    )
    assert syn_err.status_code == 200
    assert syn_err.json()["validation_status"] == "syntax_error"
    assert syn_err.json()["execution_report"]["executed"] is False

    # 2. Invalid structure (no assert/raises)
    struct_err = client.post(
        "/api/v1/tests/validate",
        json={
            "source_code": "def add(a, b): return a + b\n",
            "test_code": "def test_no_assert():\n    x = 1 + 1\n",
        },
    )
    assert struct_err.status_code == 200
    assert struct_err.json()["validation_status"] == "invalid_structure"

    # 3. Valid syntax & structure when SANDBOX_ENABLED=false
    valid = client.post(
        "/api/v1/tests/validate",
        json={
            "source_code": "def add(a, b): return a + b\n",
            "test_code": "from target_module import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        },
    )
    assert valid.status_code == 200
    vb = valid.json()
    assert vb["source_syntax_valid"] is True
    assert vb["test_syntax_valid"] is True
    assert vb["test_structure_valid"] is True
    assert vb["validation_status"] == "syntax_valid"
    assert vb["execution_report"]["executed"] is False


def test_docker_sandbox_runner_enforces_hardened_flags_and_handles_outcomes(
    test_settings: Settings,
    db_session: Session,
) -> None:
    sandbox_settings = test_settings.model_copy(
        update={"sandbox_enabled": True, "sandbox_image": "python:3.13-slim", "sandbox_timeout_seconds": 5}
    )
    runner = DockerSandboxRunner(sandbox_settings)

    captured_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        captured_cmds.append(cmd)
        if cmd[1:3] == ["image", "inspect"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="[]", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="2 passed in 0.03s\n", stderr="")

    with patch("app.services.sandbox_runner.shutil.which", return_value="docker"), patch(
        "app.services.sandbox_runner.subprocess.run", side_effect=fake_run
    ):
        report = runner.run_pytest(
            source_code="def add(a, b): return a + b\n",
            test_code="from target_module import add\n\ndef test_add():\n    assert add(1, 2) == 3\n",
        )

    assert report.executed is True
    assert report.passed_count == 2
    assert report.failed_count == 0
    run_cmd = captured_cmds[-1]
    assert "--network=none" in run_cmd
    assert "--read-only" in run_cmd
    assert "--cap-drop=ALL" in run_cmd
    assert "--security-opt=no-new-privileges:true" in run_cmd
    assert "65534:65534" in run_cmd

    # Timeout test kills container and marks timed_out=True
    def timeout_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if cmd[1:3] == ["image", "inspect"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="[]", stderr="")
        if cmd[1] == "run":
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=5)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    with patch("app.services.sandbox_runner.shutil.which", return_value="docker"), patch(
        "app.services.sandbox_runner.subprocess.run", side_effect=timeout_run
    ):
        timeout_report = runner.run_pytest(
            source_code="while True: pass\n",
            test_code="def test_loop():\n    assert True\n",
        )
    assert timeout_report.timed_out is True
    assert timeout_report.executed is True

    # End-to-end API update of a GeneratedTest record
    app = create_app(settings=sandbox_settings)
    app.dependency_overrides[get_settings] = lambda: sandbox_settings

    def _db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _db
    with TestClient(app, raise_server_exceptions=False) as tc:
        gen_resp = tc.post(
            "/api/v1/tests/generate",
            json={"source_code": "def square(x: int) -> int:\n    return x * x\n", "use_ai": False},
        )
        assert gen_resp.status_code == 201
        gen_id = gen_resp.json()["generated_test_id"]

        with patch("app.services.sandbox_runner.shutil.which", return_value="docker"), patch(
            "app.services.sandbox_runner.subprocess.run", side_effect=fake_run
        ):
            val_resp = tc.post(
                "/api/v1/tests/validate",
                json={
                    "source_code": "def square(x: int) -> int:\n    return x * x\n",
                    "test_code": "from target_module import square\n\ndef test_sq():\n    assert square(3) == 9\n",
                    "generated_test_id": gen_id,
                },
            )
        assert val_resp.status_code == 200
        assert val_resp.json()["validation_status"] == "passed"
        assert val_resp.json()["execution_report"]["passed_count"] == 2
