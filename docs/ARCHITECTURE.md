# Architecture Overview

> **Status:** Planned & Initialized (Phase 0). Directory boundaries are established; modules will be implemented across Phases 1–7.

## 1. Layered Modular Architecture

The platform separates responsibilities into distinct layers so each module can be tested, replaced, or scaled independently without tangling HTTP transport, business logic, static analysis, AI inference, and persistence.

```mermaid
flowchart TD
    UI["React + TypeScript + Vite Frontend"] -->|HTTP / JSON| API["FastAPI API Routers (api/)"]
    API --> SVC["Application Services (services/)"]

    SVC --> STATIC["Static Analysis Engine (analyzers/)"]
    SVC --> AI["AI Provider Abstraction (ai/)"]
    SVC --> DEBUG["Debugging Service (services/)"]
    SVC --> TESTGEN["Test Generator & Validator (services/)"]

    STATIC --> AST["Python AST + Complexity Heuristics"]
    STATIC --> RUFF["Ruff Linter"]
    STATIC --> SEMGREP["Semgrep Security Rules"]

    AI --> OLLAMA["Local Ollama Server (Optional)"]
    TESTGEN --> SANDBOX["Docker Isolated Sandbox (Optional)"]

    SVC --> DB["PostgreSQL via SQLAlchemy + Alembic"]
```

---

## 2. Responsibility of Each Layer

| Layer | Directory | Responsibility | What Must NOT Live Here |
| :--- | :--- | :--- | :--- |
| **API Layer** | `backend/app/api/` | HTTP routing, status codes, dependency injection, calling services | Business logic, SQL queries, subprocess calls |
| **Schemas** | `backend/app/schemas/` | Pydantic request/response contracts & validation rules | Database ORM sessions or side effects |
| **Services** | `backend/app/services/` | Orchestrating analyzers, AI providers, and DB transactions | Raw HTTP `Request`/`Response` formatting |
| **Analyzers** | `backend/app/analyzers/` | Language-specific static analysis & complexity heuristics behind interfaces | FastAPI imports or direct DB writes |
| **AI Engine** | `backend/app/ai/` | Abstract `AIProvider` interface, prompt templates, JSON validation, Ollama client | Hardcoded coupling to route handlers |
| **Models & DB** | `backend/app/models/`, `database/` | Normalized PostgreSQL tables, indexes, sessions, Alembic migrations | Analysis algorithms |
| **Core & Utils** | `backend/app/core/`, `utils/` | Env configuration, structured logging, centralized exception handlers | Feature-specific business rules |

---

## 3. Key Architectural Decisions & Trade-offs

### Decision 1: Modular Monolith Instead of Microservices
- **Choice:** Organize the backend as a layered modular monolith inside FastAPI.
- **Why:** Runs comfortably on a single 16 GB RAM laptop with minimal operational overhead, keeps transactions ACID-compliant in one database, and still enforces clean internal boundaries (`analyzers/`, `ai/`, `services/`).
- **Trade-off:** All modules share one Python process memory space—except untrusted test execution, which is isolated into an ephemeral Docker container.

### Decision 2: Strategy / Interface Pattern for Language Analyzers & AI Providers
- **Choice:** Define abstract base interfaces for `BaseCodeAnalyzer` (enabling Python first, then Java/C++ later) and `AIProvider` (enabling Ollama locally without tying business logic to Ollama's HTTP payload).
- **Why:** Satisfies the **Open/Closed Principle** and **Dependency Inversion Principle** (SOLID), and makes unit testing effortless via mocked providers.

### Decision 3: Deterministic Static Analysis + Optional Local AI
- **Choice:** Run AST, Ruff, Semgrep, and complexity checks deterministically first; pass those findings as structured context to Ollama when enabled.
- **Why:** LLMs can hallucinate line numbers or miss syntax errors, whereas static tools are fast and deterministic. Keeping AI optional ensures the platform remains functional when Ollama is stopped or not installed.

### Decision 4: Isolated Docker Sandbox for Test Validation
- **Choice:** Never execute user-submitted code or AI-generated tests inside the FastAPI process (`exec`/`eval`/`subprocess` on host). Use a locked-down Docker container (`--network=none`, memory/CPU limits, non-root user, timeout) when Docker is available, and fall back to syntax/AST validation only when Docker is unavailable.
- **Why:** Prevents Remote Code Execution (RCE) against the host machine.
