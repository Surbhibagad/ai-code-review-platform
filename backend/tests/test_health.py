"""Tests for the health check and OpenAPI endpoints."""

from fastapi.testclient import TestClient


def test_health_endpoint_returns_healthy_status(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["environment"] == "testing"
    assert body["checks"]["api"] == "ok"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["ai_mode"] == "disabled"
    assert body["checks"]["sandbox_mode"] == "disabled"
    assert "timestamp" in body


def test_openapi_schema_is_served(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert "/health" in schema["paths"]
    assert "/api/v1/code/submit" in schema["paths"]
    assert "/api/v1/code/upload" in schema["paths"]
    assert "/api/v1/code/analyze" in schema["paths"]
    assert "/api/v1/code/review" in schema["paths"]
    assert "/api/v1/reviews" in schema["paths"]
    assert "/api/v1/dashboard/metrics" in schema["paths"]
