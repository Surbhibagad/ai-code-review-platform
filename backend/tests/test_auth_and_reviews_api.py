"""Integration tests for auth, review persistence, history pagination, ownership, and dashboard metrics."""

from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.session import get_db
from app.main import create_app


def _register_and_headers(client: TestClient, email: str, password: str = "Passw0rd123!") -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": email.split("@")[0]},
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_auth_register_login_and_duplicate_conflict(client: TestClient) -> None:
    headers = _register_and_headers(client, "alice@example.com")

    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "ALICE@example.com", "password": "AnotherPassword1!"},
    )
    assert dup.status_code == 409
    assert dup.json()["error_code"] == "CONFLICT"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Passw0rd123!"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"


def test_auth_required_mode_rejects_unauthenticated_requests(
    test_settings: Settings, db_session: Session
) -> None:
    strict_settings = test_settings.model_copy(update={"auth_required": True})
    app = create_app(settings=strict_settings)
    app.dependency_overrides[get_db] = lambda: db_session

    from app.core.config import get_settings

    app.dependency_overrides[get_settings] = lambda: strict_settings

    with TestClient(app, raise_server_exceptions=False) as strict_client:
        resp = strict_client.get("/api/v1/reviews")
        assert resp.status_code == 401
        assert resp.json()["error_code"] == "AUTHENTICATION_FAILED"


def test_review_create_history_detail_ownership_delete_and_dashboard(client: TestClient) -> None:
    alice_headers = _register_and_headers(client, "alice_dev@example.com")
    bob_headers = _register_and_headers(client, "bob_dev@example.com")

    r1 = client.post(
        "/api/v1/code/review",
        headers=alice_headers,
        json={
            "source_code": "import os\n\ndef f(x=[]):\n    return eval('1')\n",
            "language": "python",
            "filename": "unsafe.py",
            "project_name": "security-lab",
            "include_ruff": True,
            "include_semgrep": False,
        },
    )
    assert r1.status_code == 201
    rev1 = r1.json()
    assert rev1["filename"] == "unsafe.py"
    assert rev1["project_name"] == "security-lab"
    assert rev1["severity_counts"]["critical"] >= 1
    assert rev1["severity_counts"]["high"] >= 1
    assert rev1["ai_used"] is False
    assert "ai_notice" in rev1 and rev1["ai_notice"] is not None

    r2 = client.post(
        "/api/v1/code/review",
        headers=alice_headers,
        json={
            "source_code": "def add(a: int, b: int) -> int:\n    return a + b\n",
            "language": "python",
            "filename": "clean.py",
            "project_name": "security-lab",
            "include_ruff": True,
            "include_semgrep": False,
        },
    )
    assert r2.status_code == 201

    # Paginated history
    hist_page1 = client.get("/api/v1/reviews?page=1&page_size=1", headers=alice_headers)
    assert hist_page1.status_code == 200
    p1 = hist_page1.json()
    assert p1["total"] == 2
    assert p1["total_pages"] == 2
    assert len(p1["items"]) == 1

    # Filter by critical severity
    crit_hist = client.get("/api/v1/reviews?severity=critical", headers=alice_headers)
    assert crit_hist.status_code == 200
    assert crit_hist.json()["total"] == 1
    assert crit_hist.json()["items"][0]["filename"] == "unsafe.py"

    # Detail retrieval
    detail = client.get(f"/api/v1/reviews/{rev1['review_id']}", headers=alice_headers)
    assert detail.status_code == 200
    assert detail.json()["source_code"].startswith("import os")

    # Bob cannot read or delete Alice's review
    bob_get = client.get(f"/api/v1/reviews/{rev1['review_id']}", headers=bob_headers)
    assert bob_get.status_code == 403
    bob_del = client.delete(f"/api/v1/reviews/{rev1['review_id']}", headers=bob_headers)
    assert bob_del.status_code == 403

    # Dashboard metrics computed from Alice's actual stored reviews
    metrics_resp = client.get("/api/v1/dashboard/metrics", headers=alice_headers)
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()
    assert metrics["total_reviews"] == 2
    assert metrics["total_submissions"] == 2
    assert metrics["total_issues"] == rev1["total_findings"] + r2.json()["total_findings"]
    assert metrics["critical_findings"] == rev1["severity_counts"]["critical"]
    assert metrics["language_breakdown"]["python"] == 2
    assert len(metrics["recent_reviews"]) == 2
    assert len(metrics["daily_trends"]) == 1

    # Alice deletes her own review
    del_resp = client.delete(f"/api/v1/reviews/{rev1['review_id']}", headers=alice_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True

    # Missing afterwards
    missing = client.get(f"/api/v1/reviews/{rev1['review_id']}", headers=alice_headers)
    assert missing.status_code == 404

    unknown = client.get(f"/api/v1/reviews/{uuid4()}", headers=alice_headers)
    assert unknown.status_code == 404
