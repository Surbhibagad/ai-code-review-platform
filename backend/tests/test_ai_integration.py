"""Unit and integration tests for Ollama AI integration, JSON validation, and fallback."""

import json
from collections.abc import Generator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.json_utils import parse_llm_json_object, validate_structured_model
from app.ai.ollama_provider import OllamaAIProvider
from app.ai.prompts import build_code_review_prompts
from app.api.dependencies import get_ai_provider
from app.core.config import Settings, get_settings
from app.core.exceptions import AIResponseValidationError, AIServiceUnavailableError
from app.database.session import get_db
from app.main import create_app
from app.schemas.ai import AIReviewFeedback
from app.schemas.analysis import (
    AnalysisFinding,
    ComplexitySummary,
    FindingCategory,
    SeverityLevel,
)


def _ai_settings(**overrides: object) -> Settings:
    base = Settings(
        app_env="testing",
        debug=False,
        log_level="WARNING",
        database_url="sqlite+pysqlite:///:memory:",
        ai_enabled=True,
        ollama_base_url="http://localhost:11434",
        ollama_model="qwen2.5-coder:1.5b",
        ollama_max_retries=1,
        ollama_max_response_bytes=8192,
        auth_required=False,
    )
    return base.model_copy(update=overrides)


def test_parse_and_validate_llm_json_variants() -> None:
    sample = {
        "summary": "Function mutates a default list argument and uses eval.",
        "potential_bugs": [
            {
                "title": "Shared mutable default list",
                "severity": "high",
                "category": "bug_risk",
                "line_number": 1,
                "explanation": "Default list persists across invocations.",
                "why_it_matters": "Causes unexpected state leakage between calls.",
                "suggested_fix": "def f(items=None): items = items or []",
            }
        ],
        "improvements": [],
        "edge_cases": ["Empty input list"],
    }
    fenced = f"```json\n{json.dumps(sample)}\n```"
    parsed = parse_llm_json_object(fenced, max_bytes=4096)
    validated = validate_structured_model(parsed, AIReviewFeedback)

    assert validated.potential_bugs[0].is_deterministic is False
    assert validated.potential_bugs[0].verification_status == "unverified_suggestion"

    with pytest.raises(AIResponseValidationError):
        parse_llm_json_object("x" * 100, max_bytes=50)

    with pytest.raises(AIResponseValidationError):
        parse_llm_json_object("not valid json at all", max_bytes=1024)

    with pytest.raises(AIResponseValidationError):
        validate_structured_model({"summary": ""}, AIReviewFeedback)


def test_build_code_review_prompts_includes_static_context_and_untrusted_tags() -> None:
    findings = [
        AnalysisFinding(
            source_tool="python_ast",
            category=FindingCategory.SECURITY,
            severity=SeverityLevel.CRITICAL,
            line_number=2,
            rule_id="AST-DANGEROUS-EXEC",
            message="Dangerous eval()",
        )
    ]
    complexity = ComplexitySummary(
        total_functions=1,
        max_cyclomatic_complexity=2,
        average_cyclomatic_complexity=2.0,
        maintainability_index=75.5,
        functions=[],
    )
    sys_p, usr_p = build_code_review_prompts(
        source_code="eval(x)",
        language="python",
        filename="bad.py",
        static_findings=findings,
        complexity=complexity,
    )

    assert "<UNTRUSTED_SOURCE_CODE>" in sys_p
    assert "AST-DANGEROUS-EXEC" in usr_p
    assert "eval(x)" in usr_p


def test_ollama_provider_status_and_retries_with_mock_transport() -> None:
    settings = _ai_settings()
    attempts = {"chat": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "qwen2.5-coder:1.5b"}]},
            )
        if request.url.path == "/api/chat":
            attempts["chat"] += 1
            if attempts["chat"] == 1:
                raise httpx.ReadTimeout("slow local inference", request=request)
            content = json.dumps(
                {
                    "summary": "Looks reasonable after fixing mutable default.",
                    "potential_bugs": [],
                    "improvements": [],
                    "edge_cases": ["Zero division when count is 0"],
                }
            )
            return httpx.Response(200, json={"message": {"content": content}})
        return httpx.Response(404)

    provider = OllamaAIProvider(settings, transport=httpx.MockTransport(handler))
    status_info = provider.get_status()
    assert status_info.reachable is True
    assert status_info.model_available is True
    assert "qwen2.5-coder:1.5b" in status_info.available_models

    result = provider.generate_json(system_prompt="sys", user_prompt="usr")
    assert attempts["chat"] == 2
    assert result["edge_cases"] == ["Zero division when count is 0"]


def test_ollama_provider_handles_unreachable_404_and_oversized() -> None:
    settings = _ai_settings(ollama_max_retries=0, ollama_max_response_bytes=120)

    def down_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    down_provider = OllamaAIProvider(settings, transport=httpx.MockTransport(down_handler))
    status_down = down_provider.get_status()
    assert status_down.reachable is False
    with pytest.raises(AIServiceUnavailableError):
        down_provider.generate_json(system_prompt="s", user_prompt="u")

    def missing_model_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model not found"})

    missing_provider = OllamaAIProvider(
        settings, transport=httpx.MockTransport(missing_model_handler)
    )
    with pytest.raises(AIServiceUnavailableError):
        missing_provider.generate_json(system_prompt="s", user_prompt="u")

    def huge_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": "x" * 500}})

    huge_provider = OllamaAIProvider(settings, transport=httpx.MockTransport(huge_handler))
    with pytest.raises(AIResponseValidationError):
        huge_provider.generate_json(system_prompt="s", user_prompt="u")


def test_review_endpoint_with_mocked_ai_and_graceful_fallback(
    db_session: Session,
) -> None:
    settings = _ai_settings()
    captured_prompts: list[str] = []

    def ok_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5-coder:1.5b"}]})
        payload = json.loads(request.content.decode("utf-8"))
        captured_prompts.append(payload["messages"][1]["content"])
        ai_json = {
            "summary": "Detected unused import and potential ZeroDivisionError.",
            "potential_bugs": [
                {
                    "title": "Division by zero if count is 0",
                    "severity": "high",
                    "category": "bug_risk",
                    "line_number": 4,
                    "explanation": "len(items) may be zero.",
                    "why_it_matters": "Raises ZeroDivisionError on empty lists.",
                    "suggested_fix": "if not items: return 0.0",
                }
            ],
            "improvements": [],
            "edge_cases": ["Empty list []"],
        }
        return httpx.Response(200, json={"message": {"content": json.dumps(ai_json)}})

    app = create_app(settings=settings)
    app.dependency_overrides[get_settings] = lambda: settings

    def _db_override() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _db_override
    app.dependency_overrides[get_ai_provider] = lambda: OllamaAIProvider(
        settings, transport=httpx.MockTransport(ok_handler)
    )

    with TestClient(app, raise_server_exceptions=False) as tc:
        ai_status = tc.get("/api/v1/ai/status")
        assert ai_status.status_code == 200
        assert ai_status.json()["reachable"] is True
        assert ai_status.json()["model_available"] is True

        resp = tc.post(
            "/api/v1/code/review",
            json={
                "source_code": "import sys\n\ndef avg(items):\n    return sum(items) / len(items)\n",
                "language": "python",
                "filename": "avg.py",
                "include_ruff": True,
                "include_semgrep": False,
                "use_ai": True,
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ai_used"] is True
        assert body["ai_model"] == "qwen2.5-coder:1.5b"
        assert body["ai_notice"] is None
        assert body["ai_feedback"]["potential_bugs"][0]["is_deterministic"] is False
        assert (
            body["ai_feedback"]["potential_bugs"][0]["verification_status"]
            == "unverified_suggestion"
        )
        assert "AST-UNUSED-IMPORT" in captured_prompts[0]

        # Now swap AI provider to unreachable Ollama and verify graceful fallback
        def down_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("ollama down", request=request)

        app.dependency_overrides[get_ai_provider] = lambda: OllamaAIProvider(
            settings, transport=httpx.MockTransport(down_handler)
        )

        fallback_resp = tc.post(
            "/api/v1/code/review",
            json={
                "source_code": "def add(a, b=[]):\n    return a\n",
                "language": "python",
                "include_ruff": True,
                "include_semgrep": False,
                "use_ai": True,
            },
        )
        assert fallback_resp.status_code == 201
        fb = fallback_resp.json()
        assert fb["ai_used"] is False
        assert fb["ai_feedback"] is None
        assert "AI service unavailable" in (fb["ai_notice"] or "")
        assert fb["total_findings"] >= 1
