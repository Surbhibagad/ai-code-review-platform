# API Documentation (Planned for Phases 1–5)

> **Status:** Endpoint contract plan. FastAPI routes and live OpenAPI (`/docs`) will be implemented incrementally starting in **Phase 1**.

## Planned Endpoints

| Method | Path | Purpose | Target Phase |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Service health & dependency status | Phase 1 |
| `POST` | `/api/v1/code/submit` | Validate & accept source code or file upload | Phase 1 |
| `POST` | `/api/v1/code/analyze` | Run deterministic static & complexity analysis | Phase 2 |
| `POST` | `/api/v1/code/review` | Run combined static + optional AI review & persist | Phase 3 & 4 |
| `POST` | `/api/v1/debug/explain` | Analyze error message, stack trace & source code | Phase 5 |
| `POST` | `/api/v1/tests/generate` | Generate Pytest unit test suggestions | Phase 5 |
| `POST` | `/api/v1/tests/validate` | Syntax-check and sandbox-validate tests | Phase 5 |
| `GET` | `/api/v1/reviews` | Paginated review history | Phase 3 |
| `GET` | `/api/v1/reviews/{review_id}` | Detailed review, findings, complexity & tests | Phase 3 |
| `DELETE` | `/api/v1/reviews/{review_id}` | Delete a stored review record | Phase 3 |
| `GET` | `/api/v1/dashboard/metrics` | Aggregated counts & severity distribution from DB | Phase 3 |
