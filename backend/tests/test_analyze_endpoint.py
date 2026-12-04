"""API integration tests for `POST /api/v1/code/analyze`."""

from fastapi.testclient import TestClient


def test_analyze_endpoint_returns_findings_and_complexity(client: TestClient) -> None:
    code = (
        "import json\n\n"
        "def find_pairs(nums, target=[]):\n"
        "    for i in nums:\n"
        "        for j in nums:\n"
        "            if i + j == 10:\n"
        "                target.append((i, j))\n"
        "    return target\n"
    )
    response = client.post(
        "/api/v1/code/analyze",
        json={
            "source_code": code,
            "language": "python",
            "filename": "pairs.py",
            "include_ruff": True,
            "include_semgrep": False,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["syntax_valid"] is True
    assert body["filename"] == "pairs.py"
    assert body["total_findings"] >= 2
    assert body["complexity"]["total_functions"] == 1
    assert body["complexity"]["functions"][0]["max_loop_depth"] == 2
    assert body["complexity"]["functions"][0]["is_heuristic"] is True
    assert len(body["limitations"]) >= 1
    tools = {t["tool_name"]: t for t in body["tools"]}
    assert tools["python_ast"]["executed"] is True
    assert tools["complexity"]["executed"] is True
    assert tools["ruff"]["executed"] is True


def test_analyze_endpoint_reports_syntax_error_cleanly(client: TestClient) -> None:
    response = client.post(
        "/api/v1/code/analyze",
        json={"source_code": "if True\n    print('oops')\n", "language": "python"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["syntax_valid"] is False
    assert body["severity_counts"]["critical"] >= 1
    assert any(f["category"] == "syntax" for f in body["findings"])


def test_analyze_endpoint_rejects_unsupported_language_and_oversized_code(
    client: TestClient,
) -> None:
    cpp_resp = client.post(
        "/api/v1/code/analyze",
        json={"source_code": "int main() { return 0; }", "language": "cpp"},
    )
    assert cpp_resp.status_code == 400
    assert cpp_resp.json()["error_code"] == "UNSUPPORTED_LANGUAGE"

    big_resp = client.post(
        "/api/v1/code/analyze",
        json={"source_code": "x = 1\n" * 300, "language": "python"},
    )
    assert big_resp.status_code == 413
    assert big_resp.json()["error_code"] == "PAYLOAD_TOO_LARGE"
