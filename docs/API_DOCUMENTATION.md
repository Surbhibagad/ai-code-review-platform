# API Documentation

> **Current Stage:** Phase 4 Implemented (Auth, Submissions, Static Analysis, Persisted Reviews, History Pagination, Dashboard Metrics, Local Ollama AI Review & Status with Graceful Fallback). Debugging & Test Generation endpoints are planned for Phase 5.

---

## Implemented Endpoints

### Health
- `GET /health` — Reports `api`, `database` (`ok` or `unavailable`), `ai_mode`, and `sandbox_mode`.

### Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Creates a user account (`bcrypt` hashed password) and returns a Bearer JWT (`201`).
- `POST /api/v1/auth/login` — Verifies credentials and returns a Bearer JWT (`200`).
- `GET /api/v1/auth/me` — Returns the resolved user profile (`200`).
  - *Note:* When `AUTH_REQUIRED=false` (default local mode), requests without a Bearer token resolve to a local workspace user (`local@workspace.dev`). Sending a Bearer token always scopes records to that authenticated user.

### AI Provider (`/api/v1/ai`)
- `GET /api/v1/ai/status` — Checks whether `AI_ENABLED` is true, whether Ollama is reachable at `OLLAMA_BASE_URL`, which local models are available, and whether `OLLAMA_MODEL` is installed.

### Code Submission & Review (`/api/v1/code`)
- `POST /api/v1/code/submit` — Validates & persists JSON code submission (`persisted: true`).
- `POST /api/v1/code/upload` — Validates & persists UTF-8 file upload via bounded memory read.
- `POST /api/v1/code/analyze` — Runs stateless deterministic static analysis (AST, Ruff, Complexity, optional Semgrep).
- `POST /api/v1/code/review` — Runs deterministic analysis (plus optional AI in Phase 4) and persists `CodeSubmission`, `CodeReview`, and `ReviewFinding` rows atomically (`201`).

### Review History (`/api/v1/reviews`)
- `GET /api/v1/reviews?page=1&page_size=10&language=python&severity=high` — Paginated history scoped to the current user.
- `GET /api/v1/reviews/{review_id}` — Full review details (`source_code`, `findings`, `complexity`, `tools`, `generated_tests`). Enforces user ownership (`403` / `404`).
- `DELETE /api/v1/reviews/{review_id}` — Deletes a review owned by the current user (`403` / `404`).

### Dashboard (`/api/v1/dashboard`)
- `GET /api/v1/dashboard/metrics` — Computes real `total_reviews`, `total_submissions`, `total_issues`, severity distribution, `language_breakdown`, `recent_reviews`, and `daily_trends` from persisted DB rows.

---

## Planned Endpoints (Phase 5)

| Method | Path | Purpose | Target Phase |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/debug/explain` | Analyze error message, stack trace & source code | Phase 5 |
| `POST` | `/api/v1/tests/generate` | Generate Pytest unit test suggestions | Phase 5 |
| `POST` | `/api/v1/tests/validate` | Syntax-check and sandbox-validate tests | Phase 5 |
