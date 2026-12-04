"""API integration tests for JSON code submission and file upload."""

from fastapi.testclient import TestClient


def test_submit_valid_python_code_returns_metadata(client: TestClient) -> None:
    payload = {
        "source_code": "def add(a: int, b: int) -> int:\n    return a + b\n",
        "language": "python",
        "filename": "math_utils.py",
        "project_name": "  portfolio-demo  ",
    }

    response = client.post("/api/v1/code/submit", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["language"] == "python"
    assert body["filename"] == "math_utils.py"
    assert body["project_name"] == "portfolio-demo"
    assert body["line_count"] == 2
    assert body["byte_size"] == len(payload["source_code"].encode("utf-8"))
    assert len(body["code_hash"]) == 64
    assert body["status"] == "validated"
    assert body["persisted"] is False


def test_submit_without_filename_uses_default_snippet_name(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/submit",
        json={"source_code": "x = 42", "language": "python"},
    )

    assert response.status_code == 200
    assert response.json()["filename"] == "snippet.py"


def test_submit_blank_code_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/submit",
        json={"source_code": "   \n\t  ", "language": "python"},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["error_code"] == "VALIDATION_ERROR"
    assert len(body["details"]) >= 1


def test_submit_unknown_language_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/submit",
        json={"source_code": "puts 'hi'", "language": "ruby"},
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "VALIDATION_ERROR"


def test_submit_planned_but_inactive_language_returns_400(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/submit",
        json={"source_code": "class Main {}", "language": "java"},
    )

    assert response.status_code == 400
    body = response.json()
    assert body["error_code"] == "UNSUPPORTED_LANGUAGE"


def test_submit_code_exceeding_size_limit_returns_413(client: TestClient) -> None:
    oversized = "x = 1\n" * 300  # > 1024 bytes configured in test_settings
    response = client.post(
        "/api/v1/code/submit",
        json={"source_code": oversized, "language": "python"},
    )

    assert response.status_code == 413
    assert response.json()["error_code"] == "PAYLOAD_TOO_LARGE"


def test_submit_wrong_extension_returns_400(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/submit",
        json={
            "source_code": "print('hi')",
            "language": "python",
            "filename": "script.js",
        },
    )

    assert response.status_code == 400
    assert response.json()["error_code"] == "INVALID_FILE_UPLOAD"


def test_upload_valid_python_file(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/upload",
        files={"file": ("nested/dir/app.py", b"print('hello')\n", "text/x-python")},
        data={"language": "python", "project_name": "uploads"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == "app.py"
    assert body["project_name"] == "uploads"
    assert body["line_count"] == 1


def test_upload_rejects_empty_file_and_non_utf8_and_oversized(client: TestClient) -> None:
    empty_resp = client.post(
        "/api/v1/code/upload",
        files={"file": ("empty.py", b"", "text/x-python")},
        data={"language": "python"},
    )
    assert empty_resp.status_code == 400
    assert empty_resp.json()["error_code"] == "INVALID_FILE_UPLOAD"

    binary_resp = client.post(
        "/api/v1/code/upload",
        files={"file": ("bin.py", b"\xff\xfe\xfd", "application/octet-stream")},
        data={"language": "python"},
    )
    assert binary_resp.status_code == 400
    assert binary_resp.json()["error_code"] == "INVALID_FILE_UPLOAD"

    big_resp = client.post(
        "/api/v1/code/upload",
        files={"file": ("big.py", b"a" * 2049, "text/x-python")},
        data={"language": "python"},
    )
    assert big_resp.status_code == 413
    assert big_resp.json()["error_code"] == "PAYLOAD_TOO_LARGE"
