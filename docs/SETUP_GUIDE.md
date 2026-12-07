# Local Setup Guide (Windows PowerShell)

> **Current Stage:** Phase 1 (FastAPI Backend Ready)

## 1. Environment Requirements

- **OS:** Windows 10/11 (PowerShell)
- **Python:** 3.11+ (verified on Python 3.13.7)
- **Git:** 2.x
- **Node.js & npm:** Node 20+ / npm 10+ (for React + Vite frontend in Phase 6)
- **Docker Desktop:** Recommended for PostgreSQL (Phase 3), isolated test execution (Phase 5), and full containerization (Phase 7)
- **Ollama:** Optional local LLM runtime (Phase 4) — platform works in static-only mode without it

---

## 2. Activate Virtual Environment & Configure `.env`

```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform
.\backend\.venv\Scripts\Activate.ps1
```

> **Note:** If PowerShell blocks script execution with `ExecutionPolicy`, run for the current session only:
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process`

Create your local `.env` file if you have not already:

```powershell
Copy-Item .env.example .env
```

Never commit `.env` to Git.

---

## 3. Run Backend Tests (Phase 1)

```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform\backend
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

---

## 4. Run the FastAPI Development Server

```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Once running, open:
- Health Check: `http://127.0.0.1:8000/health`
- Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`


---

## 5. Run the React Frontend (Phase 6)

```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform\frontend
npm install
npm run dev
```

Frontend dev server runs on `http://localhost:5173` and proxies `/api` and `/health` to `http://127.0.0.1:8000`.

Run frontend checks:

```powershell
npm run typecheck
npm run test
npm run build
```


---

## 6. Run Full Stack with Docker Compose (Phase 7)

Ensure Docker Desktop is running, then from the repository root:

```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform
Copy-Item .env.example .env -ErrorAction SilentlyContinue
docker compose up --build -d
```

Services:
- **Frontend (Nginx):** `http://localhost:5173`
- **Backend (FastAPI + OpenAPI):** `http://127.0.0.1:8000/docs`
- **PostgreSQL 16:** `localhost:5432`

Run the local verification script (Ruff, Pytest, TypeScript, Vitest, Vite build, Docker Compose config):

```powershell
.\scripts\verify_local.ps1
```
