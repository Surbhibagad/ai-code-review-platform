# Local Setup Guide (Windows PowerShell)

> **Current Stage:** Phase 0 (Project Initialization)

## 1. Environment Requirements

- **OS:** Windows 10/11 (PowerShell)
- **Python:** 3.11+ (verified on Python 3.13.7)
- **Git:** 2.x
- **Node.js & npm:** Node 20+ / npm 10+ (for React + Vite frontend in Phase 6)
- **Docker Desktop:** Recommended for PostgreSQL (Phase 3), isolated test execution (Phase 5), and full containerization (Phase 7)
- **Ollama:** Optional local LLM runtime (Phase 4) — platform works in static-only mode without it

---

## 2. Phase 0 Verification Commands

Navigate to the project root:

```powershell
cd C:\Users\SURBHI\.gemini\antigravity\scratch\ai-code-review-platform
```

Activate the Python virtual environment:

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

> **Note:** If PowerShell blocks script execution with `ExecutionPolicy`, run for the current session only:
> `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process`

Verify Python and Git inside the virtual environment:

```powershell
python --version
pip --version
git status
```

Create your local `.env` file from the template (when starting Phase 1+):

```powershell
Copy-Item .env.example .env
```

Never commit `.env` to Git.
