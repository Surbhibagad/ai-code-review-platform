# API Documentation

> **Current Stage:** Phase 5 Implemented (All core backend APIs live: Health, Auth, Submissions, Static & Complexity Analysis, AI + Static Code Review, History & Dashboard Metrics, Debugging Assistant, Unit Test Generator & Isolated Validation).

---

## Implemented Endpoints

### Health
- `GET /health` — Reports `api`, `database` (`ok` or `unavailable`), `ai_mode`, and `sandbox_mode`.

### Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Creates a user account (`bcrypt` hashed password) and returns a Bearer JWT (`201`).
- `POST /api/v1/auth/login` — Verifies credentials and returns a Bearer JWT (`200`).
- `GET /api/v1/auth/me` — Returns the resolved user profile (`200`).

### AI Provider (`/api/v1/ai`)
- `GET /api/v1/ai/status` — Checks whether `AI_ENABLED` is true, whether Ollama is reachable at `OLLAMA_BASE_URL`, which local models are available, and whether `OLLAMA_MODEL` is installed.

### Code Submission & Review (`/api/v1/code`)
- `POST /api/v1/code/submit` — Validates & persists JSON code submission (`persisted: true`).
- `POST /api/v1/code/upload` — Validates & persists UTF-8 file upload via bounded memory read.
- `POST /api/v1/code/analyze` — Runs stateless deterministic static analysis (AST, Ruff, Complexity, optional Semgrep).
- `POST /api/v1/code/review` — Runs deterministic analysis + optional Ollama AI review and persists `CodeSubmission`, `CodeReview`, and `ReviewFinding` rows atomically (`201`).

### Debugging Assistant (`/api/v1/debug`)
- `POST /api/v1/debug/explain` — Parses error messages (`TypeError`, `ValueError`, `IndexError`, `KeyError`, `AttributeError`, `NameError`, `ImportError`, `ZeroDivisionError`, etc.) and Python tracebacks, extracts source context around the originating line, enriches with AI when available (or falls back to deterministic diagnostics), and persists a `DebuggingSession`.

### Unit Test Generator & Validation (`/api/v1/tests`)
- `POST /api/v1/tests/generate` — Extracts top-level Python function signatures via AST, proposes `normal`, `boundary`, and `invalid_input` test cases, generates Pytest code (AI-assisted when available, deterministic AST scaffold fallback), validates generated syntax, and persists a `GeneratedTest` (`201`).
- `POST /api/v1/tests/validate` — Validates Python syntax of source and test code, verifies AST test structure (`def test_*` + assertions/`pytest.raises`), and executes inside a hardened Docker container when `SANDBOX_ENABLED=true` and Docker is available (falling back cleanly to static validation without unsafe host execution).

### Review History (`/api/v1/reviews`)
- `GET /api/v1/reviews?page=1&page_size=10&language=python&severity=high` — Paginated history scoped to the current user.
- `GET /api/v1/reviews/{review_id}` — Full review details (`source_code`, `findings`, `complexity`, `tools`, `generated_tests`). Enforces user ownership (`403` / `404`).
- `DELETE /api/v1/reviews/{review_id}` — Deletes a review owned by the current user (`403` / `404`).

### Dashboard (`/api/v1/dashboard`)
- `GET /api/v1/dashboard/metrics` — Computes real `total_reviews`, `total_submissions`, `total_issues`, severity distribution, `language_breakdown`, `recent_reviews`, and `daily_trends` from persisted DB rows.
