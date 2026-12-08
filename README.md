# AI-Assisted Code Review and Debugging Platform

A full-stack software engineering workbench that combines **deterministic static analysis** (Python `ast`, Ruff, Radon, optional Semgrep), **algorithmic complexity heuristics**, **PostgreSQL persistence**, **local LLM-assisted review & debugging via Ollama (with static-only fallback)**, **Pytest generation**, and **Docker-isolated test validation**.

---

## Key Features

1. **Intelligent Static Code Review:** Detects Python syntax errors, unused imports/locals, mutable default arguments, unreachable code, bare `except:`, duplicate dictionary keys, structural function duplication (via normalized AST hashing), and security anti-patterns (`eval`/`exec`, `pickle.loads`, `subprocess(..., shell=True)`, hardcoded secrets).
2. **Algorithmic Complexity Analyzer:** Uses Radon (`cc_visit`, `mi_visit`) and AST traversal to compute cyclomatic complexity, Maintainability Index, loop nesting depth, direct recursion counts, and **clearly labeled heuristic Big-O estimates** with assumptions.
3. **Optional Local AI Code Review (Ollama):** Feeds deterministic static findings and complexity metrics as context to a local Ollama model behind an `AIProvider` interface, enforces strict Pydantic JSON validation, separates `Unverified AI Suggestions` from deterministic findings, and gracefully falls back to static-only mode when Ollama is offline.
4. **Debugging Assistant:** Parses Python tracebacks (`File "...", line N, in func`), highlights originating source lines, provides deterministic guidance for common Python exceptions (`TypeError`, `ValueError`, `IndexError`, `KeyError`, `AttributeError`, `NameError`, `ImportError`, `ZeroDivisionError`), and optionally enriches root-cause explanations via Ollama.
5. **Automated Unit Test Generator & Safe Validation:** Generates categorized (`normal`, `boundary`, `invalid_input`) Pytest suites, verifies syntax and AST test structure (`def test_*` + assertions/`pytest.raises`), and executes untrusted tests only inside a hardened Docker container (`--network=none`, `--read-only`, `--cap-drop=ALL`, non-root `65534:65534`, CPU/memory/PID caps, timeout) without unsafe host execution.
6. **Review History & Real Dashboard Metrics:** Persists submissions, reviews, findings, debugging sessions, and generated tests in PostgreSQL (`SQLAlchemy 2.0` + `Alembic`), with `bcrypt` + JWT ownership isolation and SQL-aggregated quality metrics.
7. **React + TypeScript + Monaco Frontend:** 6 responsive pages (Dashboard, Code Review, Debugging Assistant, Test Generator, Review History, Review Details) with dark/light themes and live API/DB/AI health indicators.

---

## System Architecture

```mermaid
flowchart TD
    UI["React 19 + TypeScript + Vite + Monaco UI"] -->|HTTP / JSON| API["FastAPI Routers (api/v1/)"]
    API --> MW["Middleware: Rate Limiter + Body Size Guard + CORS"]
    MW --> SVC["Application Services (services/)"]

    SVC --> STATIC["Static & Complexity Analyzers (analyzers/)"]
    SVC --> AI["AIProvider Abstraction (ai/)"]
    SVC --> DEBUG["DebuggingService"]
    SVC --> TESTGEN["TestGenerator & TestValidation Services"]

    STATIC --> AST["Python AST + Radon"]
    STATIC --> RUFF["Ruff (stdin JSON)"]
    STATIC --> SEMGREP["Semgrep (optional Linux/Docker)"]

    AI -->|Optional HTTP| OLLAMA["Local Ollama Server"]
    TESTGEN -->|Optional Isolated Run| SANDBOX["Hardened Docker Sandbox"]
    SVC --> DB["PostgreSQL 16 (SQLAlchemy + Alembic)"]
```

---

## Quick Start (Local Development on Windows PowerShell)

### 1. Backend
```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform\backend
.\.venv\Scripts\python.exe -m ruff check app tests alembic
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend
```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform\frontend
npm run typecheck
npm run test
npm run dev
```

Open `http://localhost:5173` (Frontend) or `http://127.0.0.1:8000/docs` (FastAPI OpenAPI).

### 3. Docker Compose (PostgreSQL + Backend + Frontend)
```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform
Copy-Item .env.example .env -ErrorAction SilentlyContinue
docker compose up --build -d
```

---

## Documentation Index

- [Architecture & Sequence Diagrams](./docs/ARCHITECTURE.md)
- [API Documentation](./docs/API_DOCUMENTATION.md)
- [Database Schema](./docs/DATABASE_SCHEMA.md)
- [Security Architecture & Threat Model](./docs/SECURITY.md)
- [Local Setup Guide](./docs/SETUP_GUIDE.md)
- [Amazon SDE-I Interview Preparation & Resume Summary](./docs/INTERVIEW_PREPARATION.md)
- [Project Status Tracker](./PROJECT_STATUS.md)
