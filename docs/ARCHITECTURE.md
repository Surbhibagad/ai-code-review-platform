# Architecture Overview

> **Status:** Implemented & Verified across Phases 1–7.

## 1. Layered Modular Monolith

The backend separates responsibilities into distinct packages so HTTP transport, validation schemas, business orchestration, static analysis, AI inference, container sandboxing, and SQL persistence remain decoupled and independently testable.

```mermaid
flowchart TD
    UI["React + TypeScript + Vite + Monaco Frontend"] -->|HTTP / JSON| GW["FastAPI Middleware (Rate Limit, Content-Length Guard, CORS)"]
    GW --> API["API v1 Routers (api/v1/)"]
    API --> SVC["Application Services (services/)"]

    SVC --> REG["Analyzer Registry (analyzers/registry.py)"]
    REG --> AST["PythonASTAnalyzer"]
    REG --> COMP["PythonComplexityAnalyzer (Radon + AST)"]
    REG --> RUFF["RuffAnalyzer (stdin JSON)"]
    REG --> SEM["SemgrepAnalyzer (optional host CLI)"]

    SVC --> AI["AIProvider Interface (ai/base.py)"]
    AI --> OLLAMA["OllamaAIProvider (ai/ollama_provider.py)"]

    SVC --> SBX["DockerSandboxRunner (services/sandbox_runner.py)"]
    SVC --> ORM["SQLAlchemy 2.0 Models + Alembic"]
    ORM --> PG["PostgreSQL 16 (JSONB / UUID)"]
```

---

## 2. End-to-End Code Review Sequence Flow

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as React Frontend
    participant API as FastAPI /api/v1/code/review
    participant AN as AnalysisService (AST+Ruff+Radon)
    participant AI as OllamaAIProvider (Optional)
    participant DB as PostgreSQL

    Dev->>UI: Submit Python code
    UI->>API: POST /api/v1/code/review
    API->>AN: analyze_code()
    AN-->>API: Deterministic findings + heuristic complexity
    alt AI_ENABLED=true and syntax_valid=true
        API->>AI: generate_json(code + static findings context)
        alt Ollama reachable & valid JSON
            AI-->>API: Validated AIReviewFeedback
        else Ollama offline / timeout / invalid JSON
            AI-->>API: Fallback notice (ai_used=false)
        end
    end
    API->>DB: Atomic commit (Submission + Review + Findings)
    DB-->>API: Persisted ReviewDetailResponse
    API-->>UI: 201 Created (deterministic + AI sections clearly separated)
```

---

## 3. Layer Responsibilities

| Layer | Directory | Responsibility |
| :--- | :--- | :--- |
| **Core & Security** | `backend/app/core/` | Typed `.env` settings, logging, centralized error envelope, `bcrypt` + JWT, sliding-window rate limiter |
| **API Layer** | `backend/app/api/v1/` | Thin FastAPI routers (`health`, `auth`, `ai`, `code`, `debug`, `tests_api`, `reviews`, `dashboard`) |
| **Schemas** | `backend/app/schemas/` | Pydantic v2 request/response contracts & strict AI output validation |
| **Services** | `backend/app/services/` | Orchestration (`SubmissionService`, `AnalysisService`, `ReviewService`, `AIReviewService`, `DebuggingService`, `TestGeneratorService`, `TestValidationService`, `DockerSandboxRunner`, `AuthService`) |
| **Analyzers** | `backend/app/analyzers/` | `BaseCodeAnalyzer` strategy implementations (`PythonASTAnalyzer`, `PythonComplexityAnalyzer`, `RuffAnalyzer`, `SemgrepAnalyzer`) |
| **AI Engine** | `backend/app/ai/` | `AIProvider` interface, prompt templates with `<UNTRUSTED_SOURCE_CODE>` isolation, JSON extraction, `OllamaAIProvider` |
| **Database** | `backend/app/database/`, `models/`, `alembic/` | 7 normalized entities, indexes, cascade deletes, Alembic migrations |

---

## 4. Key Architectural Trade-offs

1. **Modular Monolith over Microservices:** Keeps latency low, ACID persistence simple, and RAM footprint small on a 16 GB laptop, while still isolating untrusted test execution inside ephemeral Docker containers.
2. **Deterministic Tools + Optional Local AI:** Static tools provide exact line numbers and syntax/rule guarantees; Ollama adds higher-level reasoning only when available and never blocks core workflows.
3. **Read-Optimized Severity Counters on `code_reviews`:** Pre-aggregating `critical_count`..`info_count` alongside normalized `review_findings` rows makes dashboard metrics and severity-filtered history queries fast.
