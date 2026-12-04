# AI-Assisted Code Review and Debugging Platform

A full-stack developer productivity platform that combines **deterministic static code analysis**, **algorithmic complexity heuristics**, **PostgreSQL review history**, **local LLM-powered code review & debugging (via Ollama)**, and **isolated Pytest validation**.

> **Current Stage:** Phase 0 (Project Initialization) — directory layout, Git repository, virtual environment, and architecture documentation are set up. Backend, analyzers, database, AI, and frontend modules will be built incrementally in Phases 1–8. See [PROJECT_STATUS.md](./PROJECT_STATUS.md).

---

## Core Design Principles

1. **Hybrid Intelligence (Deterministic + Probabilistic):** Traditional tools (Python `ast`, Ruff, Semgrep) catch deterministic syntax, style, and known security patterns; local AI (Ollama) provides contextual reasoning, bug explanations, and test suggestions—never as a mandatory dependency.
2. **Graceful Degradation:** If Ollama or Docker is unavailable on a developer's machine, static analysis, complexity heuristics, and syntax validation still work cleanly.
3. **Security-First Handling of Untrusted Code:** User-submitted code is treated as untrusted input—never executed inside the FastAPI host process.
4. **Local-First & Cost-Free:** Designed to run locally on a standard 16 GB RAM Windows laptop with zero paid APIs or cloud dependencies.

---

## Planned Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Backend** | Python 3.13, FastAPI, Pydantic, SQLAlchemy, Alembic |
| **Static Analysis** | Python `ast`, Ruff, Semgrep, Radon / custom AST heuristics |
| **Local AI** | Ollama (lightweight local coding model, optional fallback mode) |
| **Database** | PostgreSQL |
| **Frontend** | React, TypeScript, Vite, Modern CSS, Monaco Editor |
| **Testing** | Pytest, HTTPX, React Testing Library / Vitest |
| **DevOps** | Git, Docker, Docker Compose, GitHub Actions |

---

## Project Structure

```text
ai-code-review-platform/
├── backend/
│   ├── app/
│   │   ├── api/         # FastAPI route handlers (thin HTTP layer)
│   │   ├── core/        # Settings, logging, exception handlers, security config
│   │   ├── database/    # SQLAlchemy engine, session management, Alembic setup
│   │   ├── models/      # ORM database models
│   │   ├── schemas/     # Pydantic request/response contracts
│   │   ├── services/    # Business logic orchestration
│   │   ├── analyzers/   # AST, Ruff, Semgrep, and complexity analyzers
│   │   ├── ai/          # AI provider abstraction, Ollama client, prompt templates
│   │   └── utils/       # Shared helpers and validators
│   ├── tests/           # Pytest unit & integration tests
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/  # Reusable UI components
│       ├── pages/       # Dashboard, Code Review, Debugger, Test Gen, History
│       ├── services/    # Typed API client layer
│       ├── hooks/       # Custom React hooks
│       ├── types/       # TypeScript interfaces
│       └── assets/
├── docs/                # Architecture, API, DB schema, Security, Setup, Interview Prep
├── .github/workflows/   # CI/CD workflows
├── scripts/             # Utility & verification scripts
├── .env.example
├── .gitignore
├── PROJECT_STATUS.md
└── README.md
```

---

## Documentation Index

- [Architecture Overview](./docs/ARCHITECTURE.md)
- [Local Setup Guide](./docs/SETUP_GUIDE.md)
- [Security Architecture & Threat Model](./docs/SECURITY.md)
- [Database Schema (Planned)](./docs/DATABASE_SCHEMA.md)
- [API Documentation (Planned)](./docs/API_DOCUMENTATION.md)
- [Amazon SDE-I Interview Preparation](./docs/INTERVIEW_PREPARATION.md)
- [Project Status Tracker](./PROJECT_STATUS.md)
