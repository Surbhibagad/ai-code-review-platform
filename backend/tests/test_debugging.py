"""Unit and integration tests for the debugging assistant endpoint."""

import json
from collections.abc import Generator

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.ollama_provider import OllamaAIProvider
from app.api.dependencies import get_ai_provider
from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.main import create_app
from app.models.debugging import DebuggingSession


@pytest.mark.parametrize(
    ("error_msg", "expected_type"),
    [
        ("TypeError: unsupported operand type(s) for +: 'int' and 'str'", "TypeError"),
        ("ValueError: invalid literal for int() with base 10: 'abc'", "ValueError"),
        ("IndexError: list index out of range", "IndexError"),
        ("KeyError: 'user_id'", "KeyError"),
        ("AttributeError: 'NoneType' object has no attribute 'split'", "AttributeError"),
        ("NameError: name 'total_sum' is not defined", "NameError"),
        ("ImportError: cannot import name 'foo' from 'bar'", "ImportError"),
        ("ZeroDivisionError: division by zero", "ZeroDivisionError"),
    ],
)
def test_debug_explain_supports_common_python_errors_deterministically(
    client: TestClient,
    db_session: Session,
    error_msg: str,
    expected_type: str,
) -> None:
    response = client.post(
        "/api/v1/debug/explain",
        json={
            "error_message": error_msg,
            "language": "python",
            "use_ai": False,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["error_type"] == expected_type
    assert body["is_deterministic"] is True
    assert body["ai_used"] is False
    assert len(body["suggested_fixes"]) >= 1
    stored = db_session.scalars(select(DebuggingSession)).all()
    assert len(stored) >= 1


def test_debug_explain_parses_traceback_and_extracts_source_context(client: TestClient) -> None:
    trace = (
        "Traceback (most recent call last):\n"
        '  File "avg.py", line 4, in calculate_average\n'
        "    return sum(values) / len(values)\n"
        "ZeroDivisionError: division by zero\n"
    )
    source = (
        "def calculate_average(values):\n"
        "    if values is None:\n"
        "        return 0\n"
        "    return sum(values) / len(values)\n"
    )
    response = client.post(
        "/api/v1/debug/explain",
        json={
            "error_message": "ZeroDivisionError: division by zero",
            "stack_trace": trace,
            "source_code": source,
            "language": "python",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["frames"]) == 1
    assert body["origin_line"] == 4
    assert "sum(values) / len(values)" in (body["origin_context"] or "")


def test_debug_explain_with_mocked_ai_and_unavailable_fallback(
    test_settings: Settings,
    db_session: Session,
) -> None:
    ai_settings = test_settings.model_copy(update={"ai_enabled": True})

    def ok_handler(_request: httpx.Request) -> httpx.Response:
        content = json.dumps(
            {
                "explanation": "Calling .split() on None raises AttributeError.",
                "likely_root_cause": "dict.get('name') returned None when key was absent.",
                "origin_hint": "line 2 in parse_name",
                "suggested_fixes": ["Provide a default string: data.get('name', '')"],
                "corrected_code": "name = data.get('name', '')\nreturn name.split()",
                "change_explanation": "Supplying an empty string fallback avoids NoneType.",
            }
        )
        return httpx.Response(200, json={"message": {"content": content}})

    app = create_app(settings=ai_settings)
    app.dependency_overrides[get_settings] = lambda: ai_settings

    def _db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_ai_provider] = lambda: OllamaAIProvider(
        ai_settings, transport=httpx.MockTransport(ok_handler)
    )

    with TestClient(app, raise_server_exceptions=False) as tc:
        ok_resp = tc.post(
            "/api/v1/debug/explain",
            json={"error_message": "AttributeError: 'NoneType' object has no attribute 'split'"},
        )
        assert ok_resp.status_code == 200
        ok_body = ok_resp.json()
        assert ok_body["ai_used"] is True
        assert ok_body["is_deterministic"] is False
        assert "data.get" in (ok_body["corrected_code"] or "")

        def down_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("down", request=request)

        app.dependency_overrides[get_ai_provider] = lambda: OllamaAIProvider(
            ai_settings, transport=httpx.MockTransport(down_handler)
        )
        fb_resp = tc.post(
            "/api/v1/debug/explain",
            json={"error_message": "KeyError: 'missing'"},
        )
        assert fb_resp.status_code == 200
        fb_body = fb_resp.json()
        assert fb_body["ai_used"] is False
        assert "AI debugging unavailable" in (fb_body["ai_notice"] or "")
