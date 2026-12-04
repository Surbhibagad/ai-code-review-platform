# API Documentation

> **Current Stage:** Phase 2 Implemented (`GET /health`, `POST /api/v1/code/submit`, `POST /api/v1/code/upload`, `POST /api/v1/code/analyze`, `/docs`, `/openapi.json`). Remaining endpoints are planned for Phases 3–5.

---

## Implemented Endpoints (Phase 1)

### 1. `GET /health`
Returns service health and current subsystem configuration state.

**Response (`200 OK`):**
```json
{
  "status": "healthy",
  "app_name": "AI-Assisted Code Review & Debugging Platform",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-12-04T05:30:00Z",
  "checks": {
    "api": "ok",
    "ai_mode": "disabled",
    "sandbox_mode": "disabled"
  }
}
```

### 2. `POST /api/v1/code/submit`
Validates source code submitted as JSON (`CodeSubmitRequest`), enforces language & byte-size rules, sanitizes optional filenames against path traversal, and returns metadata (`CodeSubmissionResponse`).

**Request (`application/json`):**
```json
{
  "source_code": "def add(a: int, b: int) -> int:\n    return a + b\n",
  "language": "python",
  "filename": "math_utils.py",
  "project_name": "portfolio-demo"
}
```

**Status Codes:**
- `200 OK` — Validated submission metadata returned (`persisted: false` until Phase 3).
- `400 Bad Request` — `UNSUPPORTED_LANGUAGE` (e.g., `java`/`cpp` before Phase 2+ support) or `INVALID_FILE_UPLOAD` (wrong extension or unsafe filename).
- `413 Content Too Large` — `PAYLOAD_TOO_LARGE` (exceeds `MAX_CODE_SIZE_BYTES`).
- `422 Unprocessable Entity` — `VALIDATION_ERROR` (blank code or unknown enum).

### 3. `POST /api/v1/code/upload`
Validates a UTF-8 source file uploaded via `multipart/form-data` using a bounded memory read (`MAX_UPLOAD_SIZE_BYTES + 1`) and path traversal sanitization.

**Form Fields:**
- `file` (required): Source file (`.py` for Python).
- `language` (optional, default `python`): Target language.
- `project_name` (optional): Project label.

### 4. `POST /api/v1/code/analyze`
Runs deterministic static analysis (Python `ast`, Ruff via stdin, Semgrep when available on host) and Radon + AST complexity heuristics.

**Request (`application/json`):**
```json
{
  "source_code": "def f(items=[]):\n    return items\n",
  "language": "python",
  "filename": "example.py",
  "include_ruff": true,
  "include_semgrep": true
}
```

**Response (`200 OK`):** Includes `syntax_valid`, `total_findings`, `severity_counts`, sorted `findings` (each marked `is_deterministic: true`), `complexity` (Radon cyclomatic complexity, maintainability index, loop depth, direct recursion count, and labeled heuristic Big-O estimates with assumptions), per-tool `tools` execution status, and explicit `limitations`.

---

## Planned Endpoints (Phases 3–5)

| Method | Path | Purpose | Target Phase |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/code/review` | Run combined static + optional AI review & persist | Phase 3 & 4 |
| `POST` | `/api/v1/debug/explain` | Analyze error message, stack trace & source code | Phase 5 |
| `POST` | `/api/v1/tests/generate` | Generate Pytest unit test suggestions | Phase 5 |
| `POST` | `/api/v1/tests/validate` | Syntax-check and sandbox-validate tests | Phase 5 |
| `GET` | `/api/v1/reviews` | Paginated review history | Phase 3 |
| `GET` | `/api/v1/reviews/{review_id}` | Detailed review, findings, complexity & tests | Phase 3 |
| `DELETE` | `/api/v1/reviews/{review_id}` | Delete a stored review record | Phase 3 |
| `GET` | `/api/v1/dashboard/metrics` | Aggregated counts & severity distribution from DB | Phase 3 |
