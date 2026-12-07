"""End-to-end smoke check verifying FastAPI endpoints against a live PostgreSQL database."""

import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings, get_settings  # noqa: E402
from app.main import create_app  # noqa: E402


def main() -> None:
    db_url = os.environ["DATABASE_URL"]
    settings = Settings(
        database_url=db_url,
        ai_enabled=False,
        sandbox_enabled=False,
        rate_limit_enabled=False,
    )
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app) as client:
        health = client.get("/health").json()
        assert health["checks"]["database"] == "ok", health

        rev = client.post(
            "/api/v1/code/review",
            json={
                "source_code": "def f(x=[]):\n    return x\n",
                "language": "python",
                "include_semgrep": False,
            },
        ).json()
        assert rev["total_findings"] >= 1, rev

        hist = client.get("/api/v1/reviews").json()
        assert hist["total"] == 1, hist

        metrics = client.get("/api/v1/dashboard/metrics").json()
        assert metrics["total_reviews"] == 1, metrics

        dbg = client.post(
            "/api/v1/debug/explain",
            json={"error_message": "KeyError: 'missing_id'"},
        ).json()
        assert dbg["error_type"] == "KeyError", dbg

        gen = client.post(
            "/api/v1/tests/generate",
            json={
                "source_code": "def add(a: int, b: int) -> int:\n    return a + b\n",
                "use_ai": False,
            },
        ).json()
        assert gen["syntax_valid"] is True, gen

        val = client.post(
            "/api/v1/tests/validate",
            json={
                "source_code": "def add(a: int, b: int) -> int:\n    return a + b\n",
                "test_code": gen["pytest_code"],
                "generated_test_id": gen["generated_test_id"],
            },
        ).json()
        assert val["validation_status"] == "syntax_valid", val

        deleted = client.delete(f"/api/v1/reviews/{rev['review_id']}").json()
        assert deleted["deleted"] is True, deleted

        print("POSTGRES_E2E_OK")


if __name__ == "__main__":
    main()
